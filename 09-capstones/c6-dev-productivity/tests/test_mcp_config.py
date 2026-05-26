import json

from mcp_config import parse_mcp_config


def test_happy_env_var_substitution() -> None:
    raw = {
        "servers": {
            "github": {
                "command": "npx",
                "args": ["-y", "@modelcontextprotocol/server-github"],
                "env": {"GITHUB_TOKEN": "${GITHUB_TOKEN}"},
            }
        }
    }
    cfg, err = parse_mcp_config(raw, env={"GITHUB_TOKEN": "ghp_real_value_from_env"})
    assert err is None
    assert cfg is not None
    assert cfg.servers[0].env["GITHUB_TOKEN"] == "ghp_real_value_from_env"


def test_unset_env_var_rejected() -> None:
    raw = {"servers": {"x": {"command": "c", "env": {"K": "${MISSING}"}}}}
    cfg, err = parse_mcp_config(raw, env={})
    assert cfg is None
    assert err == "server_x_unset_env_var:MISSING"


def test_hardcoded_secret_in_literal_value_rejected() -> None:
    raw = {
        "servers": {
            "github": {
                "command": "npx",
                "env": {"GITHUB_TOKEN": "ghp_aaaaaaaaaaaaaaaaaaaaaaaa"},
            }
        }
    }
    cfg, err = parse_mcp_config(raw, env={})
    assert cfg is None
    assert err == "server_github_hardcoded_secret:GITHUB_TOKEN"


def test_bearer_literal_via_env_still_rejected() -> None:
    # User cheats by putting the literal Bearer prefix in .mcp.json and only
    # the token via env — parser still catches it because the final string
    # matches the Bearer-literal pattern.
    raw = {
        "servers": {
            "linear": {
                "command": "npx",
                "env": {"AUTH": "Bearer ${LINEAR_API_KEY}"},
            }
        }
    }
    cfg, err = parse_mcp_config(raw, env={"LINEAR_API_KEY": "lin_aaaaaaaaaaaaaaaa"})
    assert cfg is None
    assert err == "server_linear_hardcoded_secret:AUTH"


def test_parses_from_json_string() -> None:
    raw = json.dumps(
        {"servers": {"db": {"command": "psql", "args": ["--list"], "env": {}}}}
    )
    cfg, err = parse_mcp_config(raw, env={})
    assert err is None
    assert cfg is not None
    assert cfg.servers[0].name == "db"


def test_invalid_json_string() -> None:
    cfg, err = parse_mcp_config("{ not json }", env={})
    assert cfg is None
    assert err is not None and err.startswith("invalid_json:")


def test_missing_command_rejected() -> None:
    cfg, err = parse_mcp_config({"servers": {"x": {"env": {}}}}, env={})
    assert cfg is None
    assert err == "server_x_missing_command"


def test_missing_servers_rejected() -> None:
    cfg, err = parse_mcp_config({}, env={})
    assert cfg is None
    assert err == "missing_servers"
