"""Build a self-contained offline browser edition with no external resources."""
from base64 import b64encode
from pathlib import Path
import argparse
from web_assets import generate, ROOT, WEB


def build():
    generate(check=True)
    page = (ROOT / "index.html").read_text(encoding="utf8")
    page = page.replace('<html lang="en">', '<html lang="en" data-offline>')
    icon = "data:image/svg+xml;base64," + b64encode((WEB / "mark.svg").read_bytes()).decode()
    page = page.replace("web/mark.svg", icon)
    page = page.replace('<link rel="stylesheet" href="web/style.css">',
                        "<style>\n" + (WEB / "style.css").read_text(encoding="utf8") + "\n</style>")
    scripts = []
    for src in ("training", "portable", "archive", "batch", "presenter", "app"):
        tag = f'<script defer src="web/{src}.js"></script>'
        source = (WEB / (src + ".js")).read_text(encoding="utf8")
        if tag not in page or "</script" in source.lower():
            raise ValueError("Script cannot be safely inlined")
        page = page.replace(tag, "")
        scripts.append("<script>\n" + source + "\n</script>")
    page = page.replace("</body>", "\n".join(scripts) + "\n</body>")
    # This version has no bridge, including when it is served from a local web server.
    policy = ("default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
              "img-src data:; connect-src 'none'; base-uri 'none'; form-action 'none'")
    page = page.replace("<head>", '<head>\n  <meta http-equiv="Content-Security-Policy" content="'
                        + policy + '">')
    return page


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "dist/AgentGuard.html")
    parser.add_argument("--demo", action="store_true", help="Start with the guided demo")
    args = parser.parse_args()
    target = args.output
    content = build()
    if args.demo:
        content = content.replace('<html lang="en" data-offline>', '<html lang="en" data-offline data-demo>')
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("x", encoding="utf8", newline="\n") as stream:
        stream.write(content)
    print("Created", target.name)
