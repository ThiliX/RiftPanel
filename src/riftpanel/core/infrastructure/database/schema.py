"""Schema history. Add new entries; never edit one that has been released."""

MIGRATIONS: tuple[str, ...] = (
    # 1: library
    """
    CREATE TABLE comics (
        id INTEGER PRIMARY KEY,
        title TEXT NOT NULL,
        series TEXT NOT NULL DEFAULT '',
        issue_number TEXT NOT NULL DEFAULT '',
        volume TEXT NOT NULL DEFAULT '',
        description TEXT NOT NULL DEFAULT '',
        cover_page_id INTEGER REFERENCES pages(id) ON DELETE SET NULL,
        source_type TEXT NOT NULL,
        source_location TEXT NOT NULL UNIQUE COLLATE NOCASE,
        favorite INTEGER NOT NULL DEFAULT 0,
        order_confirmed INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    );
    CREATE INDEX comics_cover ON comics(cover_page_id);
    CREATE TABLE pages (
        id INTEGER PRIMARY KEY,
        comic_id INTEGER NOT NULL REFERENCES comics(id) ON DELETE CASCADE,
        auto_order INTEGER NOT NULL,
        page_order INTEGER,  -- NULL: the user left this page out
        source_locator TEXT NOT NULL,
        width INTEGER NOT NULL,
        height INTEGER NOT NULL,
        file_size INTEGER NOT NULL,
        rotation INTEGER NOT NULL DEFAULT 0,
        checksum TEXT NOT NULL DEFAULT '',
        UNIQUE (comic_id, source_locator)
    );
    CREATE INDEX pages_order ON pages(comic_id, page_order);
    CREATE TABLE collections (
        id INTEGER PRIMARY KEY,
        name TEXT NOT NULL UNIQUE COLLATE NOCASE,
        description TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL
    );
    CREATE TABLE collection_comics (
        collection_id INTEGER NOT NULL REFERENCES collections(id) ON DELETE CASCADE,
        comic_id INTEGER NOT NULL REFERENCES comics(id) ON DELETE CASCADE,
        PRIMARY KEY (collection_id, comic_id)
    ) WITHOUT ROWID;
    CREATE INDEX collection_comics_comic ON collection_comics(comic_id);
    CREATE TABLE reading_progress (
        comic_id INTEGER PRIMARY KEY REFERENCES comics(id) ON DELETE CASCADE,
        current_page_index INTEGER NOT NULL DEFAULT 0,
        last_opened_at TEXT,
        completed INTEGER NOT NULL DEFAULT 0,
        completion_date TEXT
    );
    CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL) WITHOUT ROWID;
    """,
    # 2: bookmarks and a reading direction for each comic
    """
    ALTER TABLE comics ADD COLUMN reading_direction TEXT;  -- NULL: use the app's default
    CREATE TABLE bookmarks (
        id INTEGER PRIMARY KEY,
        comic_id INTEGER NOT NULL REFERENCES comics(id) ON DELETE CASCADE,
        page_id INTEGER NOT NULL UNIQUE REFERENCES pages(id) ON DELETE CASCADE,
        label TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL
    );
    CREATE INDEX bookmarks_comic ON bookmarks(comic_id);
    """,
    # 3: pages read each day (the user's own local date), for the reading stats on Home
    """
    CREATE TABLE reading_days (
        day TEXT PRIMARY KEY,  -- YYYY-MM-DD
        pages INTEGER NOT NULL DEFAULT 0
    ) WITHOUT ROWID;
    """,
    # 4: read as a book or as a webtoon (one long scroll)
    """
    ALTER TABLE comics ADD COLUMN layout TEXT;  -- NULL: decided from the shape of the pages
    """,
    # 5: comics downloaded from the user's Komga or Kavita server, to share reading progress
    """
    CREATE TABLE server_books (
        comic_id INTEGER PRIMARY KEY REFERENCES comics(id) ON DELETE CASCADE,
        server_id TEXT NOT NULL,
        kind TEXT NOT NULL,  -- komga or kavita
        book TEXT NOT NULL,
        base TEXT NOT NULL   -- the server's address: never a key
    );
    """,
)
