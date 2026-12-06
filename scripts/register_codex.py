"""Register only this MCP table, preserving every unrelated TOML value and byte."""
import argparse
from datetime import datetime
import json
from pathlib import Path
import re
import shutil
import sys
import tomllib

ROOT = Path(__file__).resolve().parents[1]


def configure(text, expected):
    before = tomllib.loads(text)
    existing = before.get("mcp_servers", {}).get("agent-desktops")
    if existing == expected:
        return text
    body = "[mcp_servers.agent-desktops]\n" + "\n".join(
        key + " = " + json.dumps(value, ensure_ascii=True) for key, value in expected.items()) + "\n"
    if existing is None:
        result = text.rstrip("\r\n") + "\n\n" + body
    else:
        # Do not parse/reformat the whole config or guess unusual quoted tables.
        headers = list(re.finditer(r"(?m)^\[[^\n]+\][^\n]*(?:\n|\Z)", text))
        own = next((index for index, match in enumerate(headers)
                    if re.fullmatch(r"\[mcp_servers\.agent-desktops\][ \t]*(?:#.*)?\r?\n?", match.group())), None)
        if own is None:
            raise RuntimeError("The existing AgentDesktops table needs manual inspection; no config was changed")
        start = headers[own].start()
        end = headers[own + 1].start() if own + 1 < len(headers) else len(text)
        result = text[:start] + body + "\n" + text[end:]
    after = tomllib.loads(result)
    if after.get("mcp_servers", {}).pop("agent-desktops", None) != expected:
        raise RuntimeError("AgentDesktops registration did not validate")
    before.get("mcp_servers", {}).pop("agent-desktops", None)
    # Adding the first mcp_servers table creates an empty mapping after removal.
    if not before.get("mcp_servers"):
        before.pop("mcp_servers", None)
    if not after.get("mcp_servers"):
        after.pop("mcp_servers", None)
    if before != after:
        raise RuntimeError("Registration would alter unrelated Codex settings; no config was changed")
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    config = Path.home() / ".codex/config.toml"
    skill = Path.home() / ".agents/skills/agent-desktops/SKILL.md"
    source = ROOT / "skills/agent-desktops/SKILL.md"
    source_bytes=source.read_text(encoding='utf-8').replace('__AGENTDESKTOPS_HOME__',ROOT.as_posix()).encode('utf-8')
    expected = {"command": sys.executable, "args": [str(ROOT / "agentdesktops-mcp.py")],
                "enabled": True, "tool_timeout_sec": 75}
    original = config.read_bytes() if config.exists() else b""
    text = original.decode("utf-8")
    updated = configure(text, expected)
    if args.check:
        if updated != text or not skill.exists() or skill.read_bytes() != source_bytes:
            raise RuntimeError("Registration or installed skill is outdated")
    else:
        if skill.exists() and "# AgentDesktops computer use" not in skill.read_text(encoding="utf-8"):
            raise RuntimeError("Another skill occupies the AgentDesktops directory")
        if updated != text:
            backup = ROOT / "data/agentdesktops/config-backups"
            backup.mkdir(parents=True, exist_ok=True)
            if config.exists():
                shutil.copy2(config, backup / (datetime.now().strftime("config-%Y%m%d-%H%M%S-%f.toml")))
            temporary = config.with_suffix(".agentdesktops.tmp")
            if config.exists() and config.read_bytes() != original:
                raise RuntimeError("Codex settings changed during registration; retry with the current file")
            temporary.write_text(updated, encoding="utf-8", newline="")
            temporary.replace(config)
        skill.parent.mkdir(parents=True, exist_ok=True)
        if not skill.exists() or skill.read_bytes() != source_bytes:
            skill.write_bytes(source_bytes)
    print(json.dumps({"registered": "agent-desktops", "verified": True,
                      "unrelated_settings_preserved": True, "changed_config": updated != text}))


if __name__ == "__main__":
    main()
