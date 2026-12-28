"""Small helpers around insert detection."""
import resolve_markers as rm


def test_markers_are_not_taken_from_a_video_with_a_longer_name():
    lists = ['/v/lecture 10_inserts.txt', '/v/lecture 1_v2_inserts.txt']
    assert rm.list_for_video('/v/lecture 1.mp4', lists[:1]) is None
    assert rm.list_for_video('/v/lecture 1.mp4', lists) == lists[1]
