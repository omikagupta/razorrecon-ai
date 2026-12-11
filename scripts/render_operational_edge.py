"""Render the verified Nginx policy for one operational DNS hostname."""

import argparse
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DNS_NAME = re.compile(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z](?:[a-z0-9-]{0,61}[a-z0-9])?")


def render(domain):
    if len(domain) > 253 or not DNS_NAME.fullmatch(domain):
        raise ValueError("Supply one lowercase DNS hostname without a scheme, path or port.")
    source = (ROOT / "docker/private/nginx.conf").read_text(encoding="utf-8")
    return source.replace("razorrecon.test:8443", domain).replace("razorrecon.test", domain)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("domain")
    parser.add_argument("output", type=Path)
    arguments = parser.parse_args()
    try:
        content = render(arguments.domain)
        # Existing files may be active mounts. Require a fresh output path.
        with arguments.output.open("x", encoding="utf-8", newline="\n") as output:
            output.write(content)
    except (ValueError, FileExistsError) as error:
        parser.error(str(error))
