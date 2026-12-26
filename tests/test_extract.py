from vrcx2trakt import extract


def test_parse_popcorn_palace_movie_with_release_date():
    assert extract.parse_video_name("PopcornPalace", "Pinocchio - 1940-02-23") == (
        "Pinocchio",
        1940,
        "movie",
        None,
    )


def test_parse_movie_and_chill_movie_with_year():
    assert extract.parse_video_name("Movie&Chill", "The Matrix (1999)") == (
        "The Matrix",
        1999,
        "movie",
        None,
    )


def test_parse_lsmedia_movie_with_year():
    title, year, media_type, episode = extract.parse_video_name(
        "LSMedia", "Spirited Away (2001)"
    )

    assert title == "Spirited Away"
    assert year == 2001
    assert media_type == "movie"
    assert episode is None


def test_parse_illumination_media_movie_with_year():
    assert extract.parse_video_name(
        "IlluminationMedia", "The Marksman (2021)"
    ) == ("The Marksman", 2021, "movie", None)


def test_illumination_title_from_url():
    assert extract.illumination_title_from_url(
        "https://bh2.imvrcdn.com/movies/The.Marksman.634528/"
        "The.Marksman.2021.mp4#ac=6"
    ) == ("The Marksman", 2021)


def test_fetch_illumination_rows_only_inside_illumination_world(tmp_path):
    log_path = tmp_path / "output_log_2026-09-27_19-05-49.txt"
    log_path.write_text(
        "\n".join(
            [
                "2026.09.27 19:09:46 Debug - [Behaviour] Entering Room: Popcorn Palace",
                "2026.09.27 19:10:00 Debug - Now Playing: "
                "https://bh2.imvrcdn.com/movies/Ignored.1/Ignored.2020.mp4#ac=6",
                "2026.09.27 20:12:08 Debug - [Behaviour] Entering Room: "
                "Illumination Media Player",
                "2026.09.27 20:13:37 Debug - Now Playing: "
                "https://bh2.imvrcdn.com/movies/The.Marksman.634528/"
                "The.Marksman.2021.mp4#ac=6",
            ]
        ),
        encoding="utf-8",
    )

    rows = extract.fetch_illumination_rows(tmp_path)

    assert len(rows) == 1
    assert rows[0][0].startswith("log:output_log_2026-09-27_19-05-49.txt:")
    assert rows[0][2:] == (
        "The Marksman (2021)",
        "IlluminationMedia",
        "Illumination Media Player",
    )
    assert rows[0][1].endswith("Z")


def test_parse_episode_sxe_style():
    title, year, media_type, episode = extract.parse_video_name(
        "PopcornPalace", "86 EIGHTY-SIX - S1E3"
    )

    assert title == "86 EIGHTY-SIX"
    assert year is None
    assert media_type == "episode"
    assert episode == {"show": "86 EIGHTY-SIX", "season": 1, "episode": 3}


def test_parse_episode_season_episode_style():
    title, year, media_type, episode = extract.parse_video_name(
        "PopcornPalace", "The IT Crowd Season: 1 Episode: 6"
    )

    assert title == "The IT Crowd"
    assert year is None
    assert media_type == "episode"
    assert episode == {"show": "The IT Crowd", "season": 1, "episode": 6}


def test_strip_quality_tags_and_clean_spaces():
    assert extract.strip_quality_tags("Dune 2021 1080p") == "Dune 2021"
    assert extract.strip_quality_tags("Movie [4K]") == "Movie"
    assert extract.clean_spaces("  Dune   Part   Two  ") == "Dune Part Two"


def test_parse_unknown_youtube_like_title_without_year():
    assert extract.parse_video_name("PopcornPalace", "lofi beats live stream") == (
        "lofi beats live stream",
        None,
        "unknown",
        None,
    )


def test_watched_date_from_iso_timestamp():
    assert extract.watched_date("2026-06-25T22:06:44.000Z") == "2026-06-25"


def test_collapse_rows_deduplicates_same_source_title_year_and_date():
    rows = [
        (
            1,
            "2026-06-25T22:10:00.000Z",
            "Pinocchio - 1940-02-23",
            "PopcornPalace",
            "wrld_unknown:123",
        ),
        (
            2,
            "2026-06-25T22:06:44.000Z",
            "Pinocchio - 1940-02-23",
            "PopcornPalace",
            "wrld_unknown:456",
        ),
    ]

    candidates, raw_counts = extract.collapse_rows(rows, {}, {})

    assert raw_counts["PopcornPalace"] == 2
    assert len(candidates) == 1
    candidate = candidates[0]
    assert candidate["parsed_title"] == "Pinocchio"
    assert candidate["parsed_year"] == 1940
    assert candidate["watched_date"] == "2026-06-25"
    assert candidate["watched_at"] == "2026-06-25T22:06:44.000Z"
    assert candidate["play_count"] == 2
    assert candidate["row_ids"] == [1, 2]


def test_nya_title_from_meow_playlist_segment_folder():
    playlist = (
        "#EXTM3U\n#EXTINF:10.4,\n"
        "https://iqxp-m-cdn-ahct.vrcdn.org/m/a/"
        "ThemeowAdventuresmeowofmeowTintin-yfben5RfyA_pLFe/meow_000.svg\n"
    )
    assert extract.nya_title_from_playlist(playlist) == "The Adventures of Tintin"
    # The random id can itself contain hyphens.
    assert extract.nya_title_from_playlist(
        "https://kirky-weed-s1.vrcdn.org/m/BadmeowDay-_ZMSRb-iA4dlCZvQy0v_Ul/meow_000.woff\n"
    ) == "Bad Day"


def _nya_db(urls):
    import sqlite3

    conn = sqlite3.connect(":memory:")
    conn.execute(
        "CREATE TABLE gamelog_video_play (id INTEGER PRIMARY KEY, created_at TEXT, "
        "video_url TEXT, video_name TEXT, video_id TEXT, location TEXT)"
    )
    for index, url in enumerate(urls, start=1):
        conn.execute(
            "INSERT INTO gamelog_video_play VALUES (?, ?, ?, '', '', 'wrld_x:1')",
            (index, f"2026-12-25T20:5{index}:00.000Z", url),
        )
    return conn


def test_fetch_nya_rows_reads_meow_titles_and_tmdb_links():
    from datetime import date

    conn = _nya_db([
        "https://nya.llc/stream/meow/483e9465",
        "https://nya.llc/stream/charlie/49018",
        "https://nya.llc/stream/delta/1399.2.3",
        "https://nya.llc/stream/meow/expired",
        "https://www.youtube.com/watch?v=x",
    ])
    playlists = {
        "https://nya.llc/stream/meow/483e9465":
            "https://s1.vrcdn.org/m/Flubber-qMcrfn-sExfvO5rz5NX9NW/meow_000.woff2\n",
    }
    calls = []

    def fetch(url):
        calls.append(url)
        return playlists.get(url)

    titles = {}
    rows = extract.fetch_nya_rows(conn, titles, fetch=fetch, today=date(2026, 12, 26))

    assert [row[2] for row in rows] == ["Flubber", "TMDB movie 49018", "TMDB show 1399 S2E3"]
    assert rows[1][5]["tmdb_id"] == 49018
    assert rows[2][5]["episode"]["season"] == 2
    assert titles["https://nya.llc/stream/meow/expired"]["title"] is None

    # Hits and recent misses are not fetched again; misses retry after a week.
    calls.clear()
    extract.fetch_nya_rows(conn, titles, fetch=fetch, today=date(2026, 12, 30))
    assert calls == []
    extract.fetch_nya_rows(conn, titles, fetch=fetch, today=date(2027, 1, 3))
    assert calls == ["https://nya.llc/stream/meow/expired"]

    candidates, counts = extract.collapse_rows(rows, {}, {})
    assert counts["NyaMedia"] == 3
    flubber = next(c for c in candidates if c["parsed_title"] == "Flubber")
    assert flubber["media_type"] == "movie" and "tmdb_id" not in flubber
    tmdb_movie = next(c for c in candidates if c.get("tmdb_id") == 49018)
    assert tmdb_movie["media_type"] == "movie"
