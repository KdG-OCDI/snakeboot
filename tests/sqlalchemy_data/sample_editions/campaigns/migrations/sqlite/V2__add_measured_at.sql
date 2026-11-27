-- SQLite keeps the type name as it is written: snakeboot writes a moment with its time zone as text.
ALTER TABLE campaign ADD COLUMN measured_at DATETIME;
