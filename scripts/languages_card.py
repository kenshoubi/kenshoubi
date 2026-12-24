"""Build the languages card (dark and light) from the language bytes of a user's public, non-fork repositories.

Run by .github/workflows/languages.yml; also runnable locally:
    GITHUB_TOKEN=... python3 scripts/languages_card.py --user kenshoubi --out-dir assets
Writes <out-dir>/languages.svg (dark) and <out-dir>/languages-light.svg.
"""
import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

SANS = "'Segoe UI',-apple-system,BlinkMacSystemFont,'Helvetica Neue',Helvetica,Arial,sans-serif"
MONO = "ui-monospace,SFMono-Regular,Menlo,Consolas,monospace"
THEMES = {  # same palette as the other profile cards
    "languages.svg": dict(bg0="#0b0f15", bg1="#0f141c", border="#222a35", text="#e6edf3", sub="#8b949e",
                          faint="#5b6573", track="#1b222c",
                          cats=["#67d4f5", "#f5b942", "#8b9cff", "#4f9dff", "#3b6fd8", "#a7b6d6", "#5b6577"]),
    "languages-light.svg": dict(bg0="#ffffff", bg1="#f5f7fa", border="#d0d7de", text="#1f2328", sub="#59636e",
                                faint="#8c959f", track="#e6eaef",
                                cats=["#0e7fa8", "#c27c0e", "#4f5bd5", "#1d6fe0", "#1e3a8a", "#94a3b8", "#475569"]),
}


def api(path, token):
    req = urllib.request.Request(f"https://api.github.com{path}", headers={"Accept": "application/vnd.github+json"})
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        sys.exit(f"GitHub API {path} failed: HTTP {e.code} {e.reason}")


def collect(user, token, exclude):
    totals = {}
    for repo in api(f"/users/{user}/repos?type=owner&per_page=100", token):
        if repo["fork"] or repo["archived"] or repo["name"] in exclude:
            continue
        for lang, n in api(f"/repos/{repo['full_name']}/languages", token).items():
            totals[lang] = totals.get(lang, 0) + n
    if not totals:
        sys.exit(f"no language data found for public, non-fork repositories of {user}")
    return totals


def render(totals, T, top=6):
    total = sum(totals.values())
    items = sorted(totals.items(), key=lambda kv: -kv[1])
    shown = items[:top]
    rest = sum(n for _, n in items[top:])
    if rest:
        shown.append(("Other", rest))
    # a distinct color per language; "Other" always takes the last (neutral) one
    colors = [T["cats"][i] for i in range(len(shown))]
    if rest:
        colors[-1] = T["cats"][-1]
    W, H, X0, X1 = 1000, 200, 44, 956
    segs, x = [], X0
    for (lang, n), col in zip(shown, colors):
        w = (X1 - X0) * n / total
        segs.append(f'<rect x="{x:.1f}" y="44" width="{max(w, 3):.1f}" height="8" fill="{col}"/>')
        x += w

    def legend(cols, x0, y0, dx, dy, cls_name, cls_pct, limit=None):
        out = []
        for i, ((lang, n), col) in enumerate(list(zip(shown, colors))[:limit]):
            cx, cy = x0 + (i % cols) * dx, y0 + (i // cols) * dy
            out.append(f'<rect x="{cx}" y="{cy - 11}" width="10" height="10" rx="2" fill="{col}"/>'
                       f'<text x="{cx + 20}" y="{cy}" class="{cls_name}">{lang}</text>'
                       f'<text x="{cx + dx - 44}" y="{cy}" text-anchor="end" class="{cls_pct}">{100 * n / total:.1f}%</text>')
        return "".join(out)

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Most used languages">
<defs>
  <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{T["bg0"]}"/><stop offset="1" stop-color="{T["bg1"]}"/></linearGradient>
  <clipPath id="cp"><rect width="{W}" height="{H}" rx="14"/></clipPath>
  <clipPath id="bar"><rect x="{X0}" y="44" width="{X1 - X0}" height="8" rx="4"/></clipPath>
</defs>
<style>
  .grow{{animation:grow 1.2s cubic-bezier(.2,.8,.2,1) .3s both;transform-origin:{X0}px 48px}}
  @keyframes grow{{from{{transform:scaleX(0)}}to{{transform:scaleX(1)}}}}
  .nm{{font:500 16px {SANS};fill:{T["text"]}}} .pc{{font:500 14px {MONO};fill:{T["sub"]}}}
  .nmn{{font:500 30px {SANS};fill:{T["text"]}}} .pcn{{font:500 27px {MONO};fill:{T["sub"]}}}
  .ft{{font:500 11.5px {MONO};fill:{T["faint"]};letter-spacing:2px}}
  .n{{display:none}}
  @media (max-width: 600px){{.w{{display:none}} .n{{display:inline}}}}
  @media (prefers-reduced-motion: reduce){{.grow{{animation:none}}}}
</style>
<g clip-path="url(#cp)">
<rect width="{W}" height="{H}" fill="url(#bg)"/>
<rect x="{X0}" y="44" width="{X1 - X0}" height="8" rx="4" fill="{T["track"]}"/>
<g clip-path="url(#bar)"><g class="grow">{"".join(segs)}</g></g>
<g class="w">{legend(3, X0, 104, 304, 38, "nm", "pc")}
<text x="{X1}" y="{H - 18}" text-anchor="end" class="ft">PUBLIC REPOSITORIES · BY BYTES</text></g>
<g class="n">{legend(2, X0, 110, 456, 44, "nmn", "pcn", limit=4)}</g>
</g>
<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="14" fill="none" stroke="{T["border"]}"/>
</svg>
'''


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--user", required=True)
    ap.add_argument("--out-dir", required=True, type=Path)
    ap.add_argument("--exclude", nargs="*", default=None, help="repository names to skip (default: the profile repo)")
    args = ap.parse_args()
    if not args.out_dir.is_dir():
        sys.exit(f"--out-dir {args.out_dir} is not a directory")
    exclude = set(args.exclude) if args.exclude is not None else {args.user}
    totals = collect(args.user, os.environ.get("GITHUB_TOKEN"), exclude)
    for fname, T in THEMES.items():
        (args.out_dir / fname).write_text(render(totals, T))
    print(", ".join(f"{k} {v}" for k, v in sorted(totals.items(), key=lambda kv: -kv[1])))


if __name__ == "__main__":
    main()
