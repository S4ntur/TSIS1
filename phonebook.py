import csv
import json
from connect import conn, cur

#Import/export data

def export_to_json(filename="contacts_export.json"):
    cur.execute("""
        SELECT c.first_name, c.last_name, c.email, TO_CHAR(c.birthday, 'YYYY-MM-DD'), g.name, 
               (SELECT json_agg(json_build_object('phone', p.phone, 'type', p.type)) 
                FROM phones p WHERE p.contact_id = c.id) as phone_list
        FROM contacts c
        LEFT JOIN groups g ON c.group_id = g.id
    """)
    rows = cur.fetchall()
    
    data = []
    for row in rows:
        data.append({
            "first_name": row[0],
            "last_name": row[1],
            "email": row[2],
            "birthday": row[3],
            "group": row[4],
            "phones": row[5] or []
        })
        
    with open(filename, 'w') as f:
        json.dump(data, f, indent=4)
    print(f"Exported to {filename}")

def import_from_json(filename):
    with open(filename, 'r') as f:
        data = json.load(f)
        
    for item in data:
        cur.execute("SELECT id FROM contacts WHERE first_name = %s", (item['first_name'],))
        if cur.fetchone():
            choice = input(f"Contact {item['first_name']} exists. (s)kip or (o)verwrite? ")
            if choice.lower() == 's':
                continue
            cur.execute("DELETE FROM contacts WHERE first_name = %s", (item['first_name'],))
            
        # Add group if needed
        group_id = None
        if item.get('group'):
            cur.execute("CALL move_to_group(%s, %s)", ('dummy', item['group'])) # using procedure to ensure group exists
            cur.execute("SELECT id FROM groups WHERE name = %s", (item['group'],))
            group_id = cur.fetchone()[0]

        # Insert contact
        cur.execute("""
            INSERT INTO contacts (first_name, last_name, email, birthday, group_id)
            VALUES (%s, %s, %s, %s, %s) RETURNING id
        """, (item['first_name'], item['last_name'], item.get('email'), item.get('birthday'), group_id))
        contact_id = cur.fetchone()[0]
        
        # Insert phones
        for p in item.get('phones', []):
            cur.execute("INSERT INTO phones (contact_id, phone, type) VALUES (%s, %s, %s)", 
                        (contact_id, p['phone'], p['type']))
            
    conn.commit()
    print("Import complete.")


def add_new_contact():
    print("\n--- Add New Contact ---")
    first_name = input("First name: ")
    last_name = input("Last name: ")
    email = input("Email (optional, press Enter to skip): ")
    birthday = input("Birthday (YYYY-MM-DD, optional): ")
    
    # Handle empty inputs
    if email.strip() == "": email = None
    if birthday.strip() == "": birthday = None
        
    try:
        cur.execute("""
            INSERT INTO contacts (first_name, last_name, email, birthday)
            VALUES (%s, %s, %s, %s) RETURNING id
        """, (first_name, last_name, email, birthday))
        conn.commit()
        print(f"Success! '{first_name}' was added to the database.")
        print("Note: Use the 'Add Phone' menu option to link a phone number to them.")
    except Exception as e:
        conn.rollback()
        print(f"Error adding contact: {e}")

#Search

def search_and_paginate():
    print("1) Filter by Group  2) Search by Email  3) Call Search Procedure")
    choice = input("Choice: ")
    
    query = ""
    params = ()
    
    if choice == "1":
        group = input("Group name (e.g. Family, Work): ")
        query = """
            SELECT c.first_name, c.last_name, c.email, c.birthday FROM contacts c
            JOIN groups g ON c.group_id = g.id WHERE g.name ILIKE %s
        """
        params = (group,)
    elif choice == "2":
        email = input("Email contains: ")
        query = "SELECT first_name, last_name, email, birthday FROM contacts WHERE email ILIKE %s"
        params = (f"%{email}%",)
    elif choice == "3":
        pattern = input("Search pattern (Name, Email, or Phone): ")
        query = "SELECT * FROM search_contacts(%s)"
        params = (pattern,)
    else:
        print("Invalid choice.")
        return

    #Sort
    print("\nSort results by: 1) Name  2) Birthday  3) Date Added")
    sort_choice = input("Sort Choice: ")
    
    if sort_choice == "2":
        # NULLS LAST ensures contacts without birthdays go to the bottom
        order_by = "birthday NULLS LAST" 
    elif sort_choice == "3":
        order_by = "id" # ID represents the order they were added
    else:
        order_by = "first_name" # Default to name
    # --------------------------

    #Pagination
    limit = 2
    offset = 0
    while True:
        # Add the chosen sorting to the query
        paginated_query = query + f" ORDER BY {order_by} LIMIT {limit} OFFSET {offset}"
        
        if choice == "3": 
            paginated_query = query + f" ORDER BY first_name LIMIT {limit} OFFSET {offset}"

        try:
            cur.execute(paginated_query, params)
            rows = cur.fetchall()
            
            if not rows:
                print("\nNo results found on this page.")
            else:
                print(f"\n--- Page {offset//limit + 1} ---")
                for row in rows:
                    print(row)
                    
            nav = input("\n[n]ext page, [p]revious page, [q]uit: ").lower()
            if nav == 'n':
                offset += limit
            elif nav == 'p':
                offset = max(0, offset - limit)
            elif nav == 'q':
                break
        except Exception as e:
            conn.rollback()
            print(f"Error during search: {e}")
            break


def call_add_phone():
    name = input("Contact First Name: ")
    phone = input("Phone Number: ")
    ptype = input("Type (home/work/mobile): ")
    
    cur.execute("CALL add_phone(%s::VARCHAR, %s::VARCHAR, %s::VARCHAR)", (name, phone, ptype))
    conn.commit()
    print("Procedure executed.")

def call_move_group():
    name = input("Contact First Name: ")
    group = input("Group Name: ")
    
    cur.execute("CALL move_to_group(%s::VARCHAR, %s::VARCHAR)", (name, group))
    conn.commit()
    print("Procedure executed.")


while True:
    print("\n=== PHONEBOOK MENU ===")
    print("1) Search & Paginate")
    print("2) Add New Contact (Basic)")
    print("3) Add Phone to Contact (Procedure)")
    print("4) Move Contact to Group (Procedure)")
    print("5) Export to JSON")
    print("6) Import from JSON")
    print("0) Exit")
    
    choice = input("Choice: ")
    try:
        if choice == "1": search_and_paginate()
        elif choice == "2": add_new_contact()
        elif choice == "3": call_add_phone()
        elif choice == "4": call_move_group()
        elif choice == "5": export_to_json()
        elif choice == "6": import_from_json(input("JSON filename: "))
        elif choice == "0": break
        else: print("Invalid option.")
    except Exception as e:
        conn.rollback()
        print(f"Error: {e}")

cur.close()
conn.close()