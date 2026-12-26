from vrcx2trakt import extract, match
from vrcx2trakt.trakt_client import TraktClient


def test_food_wars_episode_label_resolves_despite_show_punctuation():
    raw_name = (
        "Food Wars Shokugeki no Soma - The Memory of a Single Dish "
        "- S1E12 - 2015-06-20"
    )
    title, year, media_type, episode = extract.parse_video_name("PopcornPalace", raw_name)
    candidate = {
        "parsed_title": title,
        "parsed_year": year,
        "media_type": media_type,
        "episode": episode,
    }
    client = object.__new__(TraktClient)

    def request(method, path, **kwargs):
        if path == "/search/show":
            return [{
                "show": {
                    "title": "Food Wars! Shokugeki no Soma",
                    "year": 2015,
                    "ids": {"trakt": 94084, "slug": "food-wars-shokugeki-no-soma"},
                }
            }]
        if path == "/shows/food-wars-shokugeki-no-soma/seasons/1/episodes/12":
            return {
                "season": 1,
                "number": 12,
                "title": "The Memory of a Single Dish",
                "ids": {"trakt": 1891267},
            }
        raise AssertionError(path)

    client._request = request

    resolved = match.resolve(client, candidate)

    assert resolved is not None
    assert resolved["trakt_id"] == 1891267
    assert resolved["trakt_title"] == (
        "Food Wars! Shokugeki no Soma S1E12: The Memory of a Single Dish"
    )
    assert match.suggested_include(candidate, resolved) == 1


def test_show_details_preserve_year_and_episode_title():
    assert match.show_details_from_episode("For Life (2020) - Pilot") == (
        "For Life",
        2020,
        "Pilot",
    )


def test_episode_resolution_passes_disambiguating_metadata():
    class Client:
        def resolve_episode(
            self,
            show,
            season,
            episode,
            *,
            year=None,
            episode_title=None,
        ):
            assert (show, season, episode) == ("For Life", 1, 1)
            assert year == 2020
            assert episode_title == "Pilot"
            return {
                "show_title": "For Life",
                "episode_trakt_id": 3822237,
                "season": 1,
                "number": 1,
                "episode_title": "Pilot",
            }

    candidate = {
        "media_type": "episode",
        "episode": {
            "show": "For Life (2020) - Pilot",
            "season": 1,
            "episode": 1,
        },
    }

    resolved = match.resolve(Client(), candidate)

    assert resolved["trakt_id"] == 3822237
    assert resolved["trakt_title"] == "For Life S1E1: Pilot"


def test_episode_cache_key_includes_show_year():
    candidate = {
        "media_type": "episode",
        "episode": {
            "show": "For Life (2020) - Pilot",
            "season": 1,
            "episode": 1,
        },
    }

    assert match.cache_key(candidate) == "ep|For Life|2020|1|1"


def test_movie_cache_key_invalidates_pre_exact_title_matches():
    candidate = {
        "media_type": "movie",
        "parsed_title": "Outside the Wire",
        "parsed_year": 2016,
    }

    assert match.cache_key(candidate) == "mv2|Outside the Wire|2016"


def test_unique_exact_popcorn_title_allows_bad_source_year():
    candidate = {
        "source": "PopcornPalace",
        "media_type": "movie",
        "parsed_title": "Outside the Wire",
        "parsed_year": 2016,
    }
    resolved = {
        "trakt_title": "Outside the Wire",
        "trakt_year": 2021,
        "exact_title_match_count": 1,
    }

    assert match.suggested_include(candidate, resolved) == 1


def test_ambiguous_exact_popcorn_title_keeps_bad_year_excluded():
    candidate = {
        "source": "PopcornPalace",
        "media_type": "movie",
        "parsed_title": "The Thing",
        "parsed_year": 2000,
    }
    resolved = {
        "trakt_title": "The Thing",
        "trakt_year": 1982,
        "exact_title_match_count": 2,
    }

    assert match.suggested_include(candidate, resolved) == 0


def test_non_popcorn_year_mismatch_remains_excluded():
    candidate = {
        "source": "Movie&Chill",
        "media_type": "movie",
        "parsed_title": "Outside the Wire",
        "parsed_year": 2016,
    }
    resolved = {
        "trakt_title": "Outside the Wire",
        "trakt_year": 2021,
        "exact_title_match_count": 1,
    }

    assert match.suggested_include(candidate, resolved) == 0


def test_nya_tmdb_candidates_resolve_by_tmdb_id():
    client = object.__new__(TraktClient)

    def request(method, path, **kwargs):
        if path == "/search/tmdb/49018" and kwargs["params"] == {"type": "movie"}:
            return [{"type": "movie", "movie": {
                "title": "Insidious", "year": 2010, "ids": {"trakt": 31000, "slug": "insidious-2010"}}}]
        if path == "/search/tmdb/1399" and kwargs["params"] == {"type": "show"}:
            return [{"type": "show", "show": {
                "title": "Game of Thrones", "year": 2011, "ids": {"trakt": 1390, "slug": "game-of-thrones"}}}]
        if path == "/shows/game-of-thrones/seasons/2/episodes/3":
            return {"season": 2, "number": 3, "title": "What Is Dead May Never Die", "ids": {"trakt": 73500}}
        raise AssertionError(path)

    client._request = request
    movie = {"source": "NyaMedia", "parsed_title": "TMDB movie 49018", "media_type": "movie", "tmdb_id": 49018}
    episode = {
        "source": "NyaMedia", "parsed_title": "TMDB show 1399", "media_type": "episode",
        "tmdb_id": 1399, "episode": {"show": "TMDB show 1399", "season": 2, "episode": 3},
    }

    resolved_movie = match.resolve(client, movie)
    assert (resolved_movie["trakt_id"], resolved_movie["trakt_year"]) == (31000, 2010)
    assert match.suggested_include(movie, resolved_movie) == 1
    assert match.cache_key(movie) == "tmdb-mv|49018"
    resolved_episode = match.resolve(client, episode)
    assert resolved_episode["trakt_id"] == 73500
    assert match.cache_key(episode) == "tmdb-ep|1399|2|3"


def test_yearless_nya_title_needs_a_single_exact_trakt_match():
    cand = {"source": "NyaMedia", "media_type": "movie", "parsed_title": "Bad Day", "parsed_year": None}
    assert match.suggested_include(cand, {"trakt_id": 1, "exact_title_match_count": 1}) == 1
    assert match.suggested_include(cand, {"trakt_id": 1, "exact_title_match_count": 3}) == 0
