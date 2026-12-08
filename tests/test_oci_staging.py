import os
import stat
from io import BytesIO, StringIO

import pytest

from orion_video.oci_staging import WorkerStagingError, stage_media


@pytest.fixture
def root(tmp_path):
    root = tmp_path / "stage"
    root.mkdir(mode=0o700)
    return root


def test_staging_uses_private_paths_and_cleans_up_only_the_job(root):
    sibling = root / "keep"
    sibling.write_text("untouched")
    with stage_media(BytesIO(b"demo"), root, byte_limit=4) as media:
        assert media.source.read_bytes() == b"demo"
        assert stat.S_IMODE(media.source.stat().st_mode) == 0o600
        assert stat.S_IMODE(media.output.stat().st_mode) == 0o700
        assert stat.S_IMODE(media.source.parent.stat().st_mode) == 0o700
        media.check_before_create()
    assert list(root.iterdir()) == [sibling]


@pytest.mark.parametrize(("stream", "message"), [
    (BytesIO(b""), "empty"), (BytesIO(b"overflow"), "byte limit"),
    (StringIO("text"), "binary"),
])
def test_bad_streams_do_not_leave_directories(root, stream, message):
    with pytest.raises(WorkerStagingError, match=message), stage_media(stream, root, byte_limit=4):
        pytest.fail("staging accepted invalid input")
    assert list(root.iterdir()) == []


@pytest.mark.parametrize("kind", ["writable-parent", "public-root", "symlink-root", "symlink-parent"])
def test_untrusted_root_rejected(root, kind):
    if kind == "writable-parent":
        root.parent.chmod(0o777)
    elif kind == "public-root":
        root.chmod(0o755)
    elif kind == "symlink-root":
        alias = root.with_name("alias")
        alias.symlink_to(root)
        root = alias
    else:
        alias = root.parent.with_name(root.parent.name + "-alias")
        alias.symlink_to(root.parent)
        root = alias / root.name
    with pytest.raises(WorkerStagingError), stage_media(BytesIO(b"x"), root):
        pytest.fail("staging accepted an unsafe storage location")


@pytest.mark.parametrize("change", ["overwrite", "replace", "link", "hardlink", "output", "chmod"])
def test_job_rechecked_before_use(root, change):
    with stage_media(BytesIO(b"demo"), root) as media:
        if change == "overwrite":
            media.source.write_bytes(b"same")
        elif change == "replace":
            original = media.source.rename(media.source.with_name("old"))
            media.source.write_bytes(original.read_bytes())
            media.source.chmod(0o600)
        elif change == "link":
            media.source.unlink()
            media.source.symlink_to(media.output)
        elif change == "hardlink":
            os.link(media.source, media.source.with_name("other"))
        elif change == "output":
            (media.output / "unexpected").touch()
        else:
            media.source.chmod(0o644)
        with pytest.raises(WorkerStagingError, match="changed"):
            media.check_before_create()
    assert list(root.iterdir()) == []
