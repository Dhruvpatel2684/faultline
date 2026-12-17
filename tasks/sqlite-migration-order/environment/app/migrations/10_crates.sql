ALTER TABLE loans ADD COLUMN crate INTEGER;
UPDATE loans SET crate = 1 WHERE object_name = 'Blue bowl';
