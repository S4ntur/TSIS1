-- Procedure to add a new phone number to an existing contact
CREATE OR REPLACE PROCEDURE add_phone(p_contact_name VARCHAR, p_phone VARCHAR, p_type VARCHAR)
LANGUAGE plpgsql AS $$
DECLARE
    v_contact_id INTEGER;
BEGIN
-- Find the contact by their first name
    SELECT id INTO v_contact_id FROM contacts WHERE first_name = p_contact_name;
    
    IF FOUND THEN
        INSERT INTO phones (contact_id, phone, type) VALUES (v_contact_id, p_phone, p_type);
    ELSE
        RAISE NOTICE 'Contact % not found', p_contact_name;
    END IF;
END;
$$;

-- Procedure to move a contact to a group (creates the group if it's missing)
CREATE OR REPLACE PROCEDURE move_to_group(p_contact_name VARCHAR, p_group_name VARCHAR)
LANGUAGE plpgsql AS $$
DECLARE
    v_group_id INTEGER;
BEGIN
-- Try to find the group
    SELECT id INTO v_group_id FROM groups WHERE name = p_group_name;
    
-- If it doesn't exist, create it
    IF NOT FOUND THEN
        INSERT INTO groups (name) VALUES (p_group_name) RETURNING id INTO v_group_id;
    END IF;
    
-- Update the contact's group
    UPDATE contacts SET group_id = v_group_id WHERE first_name = p_contact_name;
END;
$$;

-- Function to search contacts by pattern (Name, Email, or Phone)
CREATE OR REPLACE FUNCTION search_contacts(p_query TEXT)
RETURNS TABLE (first_name VARCHAR, last_name VARCHAR, email VARCHAR, phone VARCHAR)
LANGUAGE plpgsql AS $$
BEGIN
    RETURN QUERY
    SELECT c.first_name, c.last_name, c.email, p.phone
    FROM contacts c
    LEFT JOIN phones p ON c.id = p.contact_id
    WHERE c.first_name ILIKE '%' || p_query || '%'
       OR c.last_name ILIKE '%' || p_query || '%'
       OR c.email ILIKE '%' || p_query || '%'
       OR p.phone ILIKE '%' || p_query || '%';
END;
$$;