BEGIN;

CREATE TABLE IF NOT EXISTS equipment_types (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name varchar(50) NOT NULL UNIQUE CHECK (btrim(name) <> '')
);

CREATE TABLE IF NOT EXISTS rooms (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    number varchar(20) NOT NULL UNIQUE CHECK (btrim(number) <> '')
);

CREATE TABLE IF NOT EXISTS equipment (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    inventory_number varchar(32) NOT NULL UNIQUE CHECK (btrim(inventory_number) <> ''),
    name varchar(100) NOT NULL CHECK (btrim(name) <> ''),
    type_id integer NOT NULL REFERENCES equipment_types(id),
    room_id integer NOT NULL REFERENCES rooms(id),
    status varchar(16) NOT NULL CHECK (status IN ('working', 'repair', 'retired'))
);

CREATE INDEX IF NOT EXISTS equipment_room_idx ON equipment (room_id);

INSERT INTO equipment_types (name) VALUES
    ('Компьютер'), ('Ноутбук'), ('Монитор'), ('Принтер'),
    ('Сканер'), ('Проектор'), ('Сетевое оборудование'), ('Другое')
ON CONFLICT (name) DO NOTHING;

COMMIT;
