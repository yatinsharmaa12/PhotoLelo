CREATE TABLE IF NOT EXISTS users (
    id integer primary key,
    email text unique,
    name text,
    password text
);

CREATE TABLE IF NOT EXISTS sessions (
    id text primary key,
    uid int references users,
    expires double precision
);

CREATE TABLE IF NOT EXISTS events (
    code text primary key,
    owner int references users,
    name text,
    description text,
    location text,
    day date,
    expires date,
    state text,
    pass text,
    uploads boolean,
    shared boolean,
    review boolean
);

CREATE TABLE IF NOT EXISTS members (
    code text references events on delete cascade,
    uid int references users,
    blocked boolean default false,
    primary key(code,uid)
);

CREATE TABLE IF NOT EXISTS tickets (
    code text references events on delete cascade,
    sid text references sessions on delete cascade,
    primary key(code,sid)
);

CREATE TABLE IF NOT EXISTS photos (
    id text primary key,
    code text references events on delete cascade,
    uid int references users,
    digest text,
    bytes int,
    faces text,
    status text,
    created timestamptz default CURRENT_TIMESTAMP,
    downloads int default 0,
    unique(code,digest)
);

CREATE TABLE IF NOT EXISTS hits (
    pid text references photos on delete cascade,
    sid text references sessions on delete cascade,
    primary key(pid,sid)
);

CREATE TABLE IF NOT EXISTS jobs (
    pid text primary key references photos on delete cascade,
    data blob not null,
    attempts integer default 0,
    retry real default 0
);

CREATE TABLE IF NOT EXISTS stars (
    pid text references photos on delete cascade,
    uid int references users,
    primary key(pid,uid)
);


