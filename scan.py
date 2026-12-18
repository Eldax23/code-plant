#!/usr/bin/env python3
"""Turn your git history into plant state (JSON on stdout).

Sources: local repos under the configured roots, plus every GitHub repo you can
access (read-only, through the `gh` CLI). Set "github": false to stay offline.
"""
import json, math, os, subprocess, sys, time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from pathlib import Path

CONFIG = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "code-plant/config.json"
CACHE = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "code-plant/github.json"
GITHUB_EVERY = 600  # seconds between GitHub checks
SKIP = {"node_modules", "target", "build", "dist", "venv", "__pycache__"}


def git(*args):
    r = subprocess.run(["git", *args], capture_output=True, text=True, errors="replace")
    return r.stdout.strip() if r.returncode == 0 else ""


def load_config():
    if CONFIG.exists():
        return json.loads(CONFIG.read_text())
    cfg = {
        "roots": ["~/Coding"],
        "depth": 4,
        "authors": [a for a in (git("config", "--global", "user.email"),
                                git("config", "--global", "user.name")) if a],
        "github": True,
        "planted": (date.today() - timedelta(days=30)).isoformat(),
    }
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    CONFIG.write_text(json.dumps(cfg, indent=2) + "\n")
    return cfg


def find_repos(root, depth):
    root = Path(root).expanduser()
    for path, dirs, files in os.walk(root):
        if ".git" in dirs or ".git" in files:
            yield Path(path)
        level = len(Path(path).relative_to(root).parts)
        dirs[:] = [] if level >= depth else [d for d in dirs if d not in SKIP and d[0] != "."]


def commits(repo, authors, since):
    # Branches and remotes rather than --all, so stashes don't count as work.
    out = git("-C", str(repo), "log", "--branches", "--remotes", "--no-merges",
              f"--since={since}T00:00:00", "--format=%at%x1f%an%x1f%ae%x1f%s")
    for line in out.splitlines():
        parts = line.split("\x1f", 3)
        if len(parts) == 4 and {parts[1].lower(), parts[2].lower()} & authors:
            yield int(parts[0]), parts[3]


def repo_name(repo):
    """Prefer the remote's name so local and GitHub copies share a flower colour."""
    url = git("-C", str(repo), "remote", "get-url", "origin").rstrip("/")
    return url.rsplit("/", 1)[-1].removesuffix(".git") or repo.name


def gh(*args):
    r = subprocess.run(["gh", "api", *args], capture_output=True, text=True, timeout=45)
    if r.returncode:
        raise RuntimeError(r.stderr.strip() or "gh failed")
    return r.stdout


def parse_time(s):
    return int(datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp())


REPOS_QUERY = """query($endCursor:String){viewer{id repositories(first:100,after:$endCursor,
 affiliations:[OWNER,COLLABORATOR,ORGANIZATION_MEMBER],
 ownerAffiliations:[OWNER,COLLABORATOR,ORGANIZATION_MEMBER],
 orderBy:{field:PUSHED_AT,direction:DESC}){pageInfo{hasNextPage endCursor}
 nodes{name owner{login} pushedAt}}}}"""
BRANCH_QUERY = """query($o:String!,$n:String!,$me:ID!,$since:GitTimestamp!,$endCursor:String){
 repository(owner:$o,name:$n){refs(refPrefix:"refs/heads/",first:50,after:$endCursor){
 pageInfo{hasNextPage endCursor} nodes{target{... on Commit{
 history(first:100,since:$since,author:{id:$me}){nodes{authoredDate messageHeadline parents{totalCount}}}}}}}}}"""


def fetch_github(since):
    """[authored, subject, repo] for your commits on every branch you can see, forks included."""
    found, me = [], None
    repos = []
    for line in gh("graphql", "--paginate", "-f", "query=" + REPOS_QUERY, "--jq", ".data.viewer").splitlines():
        page = json.loads(line)
        me = page["id"]
        repos += [n for n in page["repositories"]["nodes"] if n["pushedAt"] and n["pushedAt"] >= since]

    def branches(n):
        return n["name"], gh(
            "graphql", "--paginate", "-f", "query=" + BRANCH_QUERY, "-f", "o=" + n["owner"]["login"],
            "-f", "n=" + n["name"], "-f", "me=" + me, "-f", f"since={since}T00:00:00Z",
            "--jq", ".data.repository.refs.nodes[].target.history.nodes[]?")

    with ThreadPoolExecutor(4) as pool:
        for name, out in pool.map(branches, repos):
            for line in out.splitlines():
                c = json.loads(line)
                if c["parents"]["totalCount"] < 2:
                    found.append([parse_time(c["authoredDate"]), c["messageHeadline"], name])
    # Commits merged into other people's repos (default branches only).
    out = gh("-X", "GET", "search/commits", "--paginate", "-f", f"q=author:@me author-date:>={since}",
             "-f", "per_page=100", "--jq",
             ".items[] | select((.parents|length)<2) | [.commit.author.date, .commit.message, .repository.name]")
    for line in out.splitlines():
        when, message, name = json.loads(line)
        found.append([parse_time(when), message.split("\n")[0], name])
    return found


def github_events(since, now):
    """Cached and cumulative: survives being offline, and deleted branches don't shrink the plant."""
    cache = {"checked": 0, "since": since, "events": []}
    try:
        cache.update(json.loads(CACHE.read_text()))
    except (OSError, ValueError):
        pass
    if now - cache["checked"] >= GITHUB_EVERY or since < cache["since"]:
        try:
            merged = {(e[0], e[1]): e for e in cache["events"] + fetch_github(since)}
            cache["events"], cache["since"] = sorted(merged.values()), since
        except (OSError, RuntimeError, ValueError, TypeError, KeyError, subprocess.TimeoutExpired) as e:
            print(f"GitHub check failed, using cached commits: {e}", file=sys.stderr)
        cache["checked"] = now  # also after a failure, so it isn't retried every minute
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        tmp = CACHE.with_suffix(".tmp")
        tmp.write_text(json.dumps(cache))
        tmp.replace(CACHE)
    return cache["events"]


def health_for(last, now):
    """Fine for a day and a half, then droops steadily until bone dry at 7 days."""
    hours = (now - last) / 3600
    return max(0.0, min(1.0, 1 - (hours - 36) / (7 * 24 - 36)))


def compute(events, planted, now):
    """events: (timestamp, repo name), already deduplicated."""
    day = lambda ts: datetime.fromtimestamp(ts).date()
    days = Counter(day(ts) for ts, _ in events)
    today = day(now)
    # sqrt: steady days beat one huge commit spree.
    points = sum(math.sqrt(n) for n in days.values())
    last = max((ts for ts, _ in events), default=0)
    d = today if days[today] else today - timedelta(days=1)
    streak = 0
    while days[d]:
        streak += 1
        d -= timedelta(days=1)
    week = Counter(r for ts, r in events if now - ts < 7 * 86400)
    planted_ts = datetime.fromisoformat(planted).timestamp()
    return {
        "growth": round(1 - math.exp(-points / 45), 4),
        "health": round(health_for(last or planted_ts, now), 3),
        "total": len(events), "today": days[today], "streak": streak, "last": last,
        "week": [{"repo": r, "commits": n} for r, n in week.most_common()],
    }


def main():
    cfg = load_config()
    authors = {a.lower() for a in cfg["authors"]}
    now = time.time()
    found = [(at, subject, repo_name(repo))
             for root in cfg["roots"] for repo in find_repos(root, cfg.get("depth", 4))
             for at, subject in commits(repo, authors, cfg["planted"])]
    if cfg.get("github", True):
        found += github_events(cfg["planted"], now)
    # Rebases, forks and clones keep author time, so one commit only waters once.
    # GitHub shortens long subjects, hence the prefix.
    unique = {}
    for at, subject, name in found:
        unique.setdefault((at, subject[:40]), name)
    events = [(at, name) for (at, _), name in unique.items()]
    planted_ts = datetime.fromisoformat(cfg["planted"]).timestamp()
    events = [e for e in events if e[0] >= planted_ts]
    json.dump(compute(events, cfg["planted"], now), sys.stdout)


if __name__ == "__main__":
    main()
