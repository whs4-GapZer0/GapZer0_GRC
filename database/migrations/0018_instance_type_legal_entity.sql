-- The API and the instance form call a legal entity 'legal_entity', and new
-- Instances are stored with that value.  Older rows kept the pre-0005 name
-- 'organization'.  Store one name for the same type.
UPDATE grc.instances
SET instance_type = 'legal_entity'
WHERE instance_type = 'organization';
