from riftpanel.core.domain.enums import PageLayout
from riftpanel.core.domain.models import Page
from riftpanel.core.domain.webtoon import SLICE, decoded_size, is_webtoon, looks_like_webtoon, slices


def page(w, h, rotation=0):
    return Page("p.jpg", w, h, 1, rotation)


def test_tall_strips_look_like_a_webtoon():
    assert looks_like_webtoon([page(800, 3000), page(800, 9000), page(800, 1300)])
    assert not looks_like_webtoon([page(660, 1000)] * 5)  # printed comic pages
    assert not looks_like_webtoon([page(660, 1000)] * 3 + [page(800, 9000)])  # one fold-out strip
    assert not looks_like_webtoon([])
    assert looks_like_webtoon([page(9000, 800, rotation=90)] * 2)  # wide strips turned on their side


def test_the_comic_choice_wins():
    tall, printed = [page(800, 5000)], [page(660, 1000)]
    assert is_webtoon(None, tall) and not is_webtoon(None, printed)
    assert not is_webtoon(PageLayout.BOOK, tall)
    assert is_webtoon(PageLayout.WEBTOON, printed)


def test_decoded_size_matches_the_image_processor():
    assert decoded_size(page(800, 9000), 768) == (768, 8640)
    assert decoded_size(page(600, 2000), 768) == (600, 2000)  # never enlarged
    assert decoded_size(page(2000, 600, rotation=90), 300) == (300, 1000)


def test_tall_pages_are_cut_into_slices_that_add_up():
    shares = slices(page(800, 9000), 768)  # 8640 pixels: two full slices and a bit
    assert len(shares) == 3
    assert abs(shares[0] - SLICE / 8640) < 1e-9 and abs(sum(shares) - 1) < 1e-9
    assert slices(page(800, 1200), 768) == [1.0]
