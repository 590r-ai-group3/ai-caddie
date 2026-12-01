"""The shell wrapper the /caddie command calls: argument mapping and exit codes."""
import json

import pytest

from ai_caddie.caddie.agent import cli

from .test_agent import ctx  # noqa: F401  (fixture)


def test_cli_maps_args_and_exit_codes(ctx, monkeypatch, capsys):  # noqa: F811
    monkeypatch.setattr(cli, "load_context", lambda path: ctx)
    with pytest.raises(SystemExit) as ok:
        cli.main(["shot", "--hole", "1", "--yards-out", "150", "--offset", "-5"])
    out = json.loads(capsys.readouterr().out)
    assert ok.value.code == 0 and out["where"]["side"] == "left" and out["club"]["club"] == "7i"
    with pytest.raises(SystemExit) as bad:
        cli.main(["shot", "--hole", "99"])
    assert bad.value.code == 2 and "no hole" in json.loads(capsys.readouterr().out)["error"]
    with pytest.raises(SystemExit) as usage:
        cli.main(["shot"])
    assert usage.value.code == 2 and "needs --hole" in capsys.readouterr().err
