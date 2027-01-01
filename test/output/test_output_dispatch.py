"""
Tests for sending posts and replies to every output.
"""

from unittest.mock import MagicMock, patch

import pytest

from src.output import output as module


@pytest.fixture(name="outputs")
def _outputs():
    """
    Replace the real outputs with fakes for Bluesky and Twitter.
    """
    outputs = {}
    for name in ("bluesky", "twitter"):
        outputs[name] = MagicMock()
        outputs[name].name.return_value = name
        outputs[name].has_posted.return_value = False
        outputs[name].reply.return_value = {"id": name + "-reply"}
    with patch.object(module.output, "_outputters", list(outputs.values())):
        yield outputs


def test_reply_is_only_sent_where_the_touchdown_was_posted(outputs):
    """
    Check that a reply is only sent to the outputs that have the original post.
    """
    result = module.reply({"bluesky": {"uri": "u"}, "twitter": None}, "Update")
    assert result == {"bluesky": {"id": "bluesky-reply"}}
    outputs["bluesky"].reply.assert_called_once_with({"uri": "u"}, "Update")
    outputs["twitter"].reply.assert_not_called()


def test_post_and_clear_reach_every_output(outputs):
    """
    Check that posting and clearing posts are passed on to every output.
    """
    assert set(module.post("Hello")) == {"bluesky", "twitter"}
    module.clear_posts()
    for output in outputs.values():
        output.post.assert_called_once_with("Hello")
        output.clear_posts.assert_called_once_with()


def test_media_is_downloaded_once_and_removed(outputs):
    """
    Check that a clip is downloaded once for all outputs, then deleted.
    """
    with patch.object(module, "video") as video, \
         patch.object(module.os.path, "exists",
                      side_effect=lambda path: not path.startswith("http")):
        video.download.return_value = True
        module.post_with_media("Goal", "https://v/index.html?videoId=6409949650112")
        module.reply_with_media({"bluesky": {"uri": "u"}}, "Goal",
                                "https://v/index.html?videoId=6409949650112")
    assert video.download.call_count == 2
    assert video.remove.call_count == 2
    filename = outputs["bluesky"].post_with_media.call_args.args[1]
    assert outputs["twitter"].post_with_media.call_args.args[1] == filename
    outputs["twitter"].reply_with_media.assert_not_called()


def test_failed_download_is_not_posted(outputs):
    """
    Check that nothing is posted when the clip cannot be downloaded.
    """
    with patch.object(module, "video") as video:
        video.download.return_value = False
        assert module.post_with_media("Goal", "https://v/1") == {"bluesky": None, "twitter": None}
        assert module.reply_with_media({"bluesky": {"uri": "u"}}, "Goal",
                                       "https://v/1") == {"bluesky": None}
    outputs["bluesky"].post_with_media.assert_not_called()


def test_dry_run_only_prints():
    """
    Check that a dry run replaces the real outputs with the printer.
    """
    with patch.object(module, "BlueSky"), patch.object(module, "Tweeter"):
        output = module.Output()
        assert not output.dry_run
        assert len(output.outputters) == 2
        output.dry_run = True
        assert output.dry_run
        assert [outputter.name() for outputter in output.outputters] == ["printer"]


def test_unavailable_output_counts_as_a_failure(outputs):
    """
    Check that an output that is unavailable is recorded as failed.
    """
    outputs["twitter"].is_available.return_value = False
    with patch.object(module, "tracker") as tracker:
        assert module.post("Hello") == {"bluesky": outputs["bluesky"].post.return_value,
                                        "twitter": None}
        module.post_with_media("Hello", "", {"bluesky": True, "twitter": False})
    assert [call.args for call in tracker.record_post.call_args_list] == [
        ("bluesky", True), ("twitter", False), ("twitter", False)]


def test_unavailable_output_that_already_has_the_post_is_not_a_failure(outputs):
    """
    Check that an unavailable output is not recorded as failed if it already has the post.
    """
    outputs["twitter"].is_available.return_value = False
    with patch.object(module, "tracker") as tracker:
        module.post_with_media("Hello", "", {"bluesky": True, "twitter": True})
    tracker.record_post.assert_not_called()
