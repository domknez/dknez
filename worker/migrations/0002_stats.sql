-- daily totals per dimension, counted once per visitor per day like `counters`:
--   dim = 'country' (ISO code from Cloudflare), 'ref' (referring host only),
--         'device' (desktop / mobile / tablet)
-- nothing in here identifies a visitor
CREATE TABLE IF NOT EXISTS stats (
  day TEXT NOT NULL,
  dim TEXT NOT NULL,
  val TEXT NOT NULL,
  n   INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (day, dim, val)
);
