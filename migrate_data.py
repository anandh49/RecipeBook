import sqlite3
import os
import bcrypt  # pip install bcrypt
import shutil
from datetime import datetime

# --- CONFIGURATION ---
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_NAME = os.path.join(BASE_DIR, "recipebook.db")
STATIC_IMAGES_DIR = os.path.join(BASE_DIR, "static", "images")

# --- DATABASE HELPER ---
def get_db():
    if not os.path.exists(DB_NAME):
        print(f"❌ Error: Database file not found at {DB_NAME}")
        return None
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row  # Allows accessing columns by name
    conn.execute("PRAGMA foreign_keys = ON") # Essential for cascading deletes
    return conn

# =========================================
# SECTION 1: USER MANAGEMENT
# =========================================
def list_users(conn):
    print("\n--- 👥 CURRENT USERS ---")
    print(f" {'ID':<4} | {'USERNAME':<15} | {'EMAIL':<25} | {'ADMIN?'}")
    print("-" * 65)

    try:
        cur = conn.execute("SELECT id, username, email, is_admin FROM users")
    except sqlite3.OperationalError:
        cur = conn.execute("SELECT id, username, email, 0 as is_admin FROM users")

    users = cur.fetchall()
    if not users:
        print(" (No users found)")
    else:
        for u in users:
            admin_status = "Yes" if u['is_admin'] else "No"
            print(f" {u['id']:<4} | {u['username']:<15} | {u['email']:<25} | {admin_status}")
    print("-" * 65)

def delete_user_workflow(conn):
    list_users(conn)
    target_id = input("Enter User ID to DELETE (or Enter to cancel): ").strip()
    if not target_id: return

    cur = conn.execute("SELECT username FROM users WHERE id = ?", (target_id,))
    user = cur.fetchone()

    if user:
        if user['username'].lower() == 'admin':
            print("⚠️  Cannot delete the main 'admin' user!")
            return

        confirm = input(f"❓ Delete user '{user['username']}' and ALL their data? (y/n): ")
        if confirm.lower() == 'y':
            conn.execute("DELETE FROM users WHERE id = ?", (target_id,))
            conn.commit()
            print(f"✅ User '{user['username']}' deleted.")
    else:
        print("❌ User ID not found.")

def reset_password_workflow(conn):
    target_id = input("Enter User ID to RESET Password (or Enter to cancel): ").strip()
    if not target_id: return

    cur = conn.execute("SELECT username FROM users WHERE id = ?", (target_id,))
    user = cur.fetchone()

    if user:
        new_pass = input(f"🔑 Enter NEW password for '{user['username']}': ").strip()
        if new_pass:
            hashed = bcrypt.hashpw(new_pass.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
            conn.execute("UPDATE users SET password = ? WHERE id = ?", (hashed, target_id))
            conn.commit()
            print("✅ Password updated.")
    else:
        print("❌ User ID not found.")

def menu_users(conn):
    while True:
        print("\n=== 👥 USER MANAGEMENT ===")
        print("1. View All Users")
        print("2. Delete A User")
        print("3. Reset User Password")
        print("4. Clear All Non-Admin Users")
        print("0. Back to Main Menu")

        choice = input("Select option: ").strip()

        if choice == '1': list_users(conn)
        elif choice == '2': delete_user_workflow(conn)
        elif choice == '3': reset_password_workflow(conn)
        elif choice == '4':
            if input("❓ Delete ALL users except 'admin'? (yes/no): ").lower() == 'yes':
                conn.execute("DELETE FROM users WHERE LOWER(username) != 'admin'")
                conn.commit()
                print("✅ All non-admin users deleted.")
        elif choice == '0': break

# =========================================
# SECTION 2: RECIPE MANAGEMENT
# =========================================
def list_recipes(conn):
    print("\n--- 🍳 RECIPES ---")
    print(f" {'ID':<4} | {'TITLE':<30} | {'TYPE'}")
    print("-" * 50)
    cur = conn.execute("SELECT id, title, meal_type FROM recipes")
    recipes = cur.fetchall()
    for r in recipes:
        print(f" {r['id']:<4} | {r['title']:<30} | {r['meal_type']}")
    print("-" * 50)

def delete_recipe_workflow(conn):
    list_recipes(conn)
    target_id = input("Enter Recipe ID to DELETE (or Enter to cancel): ").strip()
    if not target_id: return

    cur = conn.execute("SELECT title FROM recipes WHERE id = ?", (target_id,))
    recipe = cur.fetchone()

    if recipe:
        if input(f"❓ Delete '{recipe['title']}'? (y/n): ").lower() == 'y':
            for ext in ['.png', '.jpg', '.jpeg', '.webp']:
                path = os.path.join(STATIC_IMAGES_DIR, recipe['title'].strip() + ext)
                if os.path.exists(path):
                    try: os.remove(path); print(f"🗑️ Deleted image: {path}")
                    except: pass

            conn.execute("DELETE FROM recipes WHERE id = ?", (target_id,))
            conn.commit()
            print("✅ Recipe deleted.")
    else:
        print("❌ Recipe ID not found.")

def menu_recipes(conn):
    while True:
        print("\n=== 🍳 RECIPE MANAGEMENT ===")
        print("1. List Recipes")
        print("2. Delete Recipe")
        print("0. Back to Main Menu")
        choice = input("Select option: ").strip()
        if choice == '1': list_recipes(conn)
        elif choice == '2': delete_recipe_workflow(conn)
        elif choice == '0': break

# =========================================
# SECTION 3: COMMENT MANAGEMENT
# =========================================
def manage_comments_workflow(conn):
    while True:
        print("\n--- 💬 MANAGE COMMENTS ---")
        query = """
            SELECT c.id, c.username, c.comment, r.title as recipe_title
            FROM comments c
            LEFT JOIN recipes r ON c.recipe_id = r.id
        """
        cur = conn.execute(query)
        comments = cur.fetchall()

        if not comments:
            print(" (No comments found)")
            print("-" * 80)
            return

        print(f" {'ID':<4} | {'USER':<15} | {'DISH':<20} | {'COMMENT'}")
        print("-" * 80)
        for c in comments:
            dish = c['recipe_title'] if c['recipe_title'] else "Unknown"
            comment_snippet = (c['comment'][:40] + '..') if len(c['comment']) > 40 else c['comment']
            print(f" {c['id']:<4} | {c['username']:<15} | {dish:<20} | {comment_snippet}")
        print("-" * 80)

        print("\nOptions: [ID] Delete specific, [C] Clear ALL, [B] Back")
        choice = input("Action: ").strip().lower()

        if choice == 'b' or choice == '': break
        elif choice == 'c':
            if input("❓ Delete ALL comments? (yes/no): ").lower() == 'yes':
                conn.execute("DELETE FROM comments")
                conn.execute("DELETE FROM sqlite_sequence WHERE name='comments'")
                conn.commit()
                print("✅ All wiped.")
        elif choice.isdigit():
            conn.execute("DELETE FROM comments WHERE id = ?", (choice,))
            conn.commit()
            print(f"✅ Comment {choice} deleted.")

# =========================================
# SECTION 4: PROJECT BACKUP (ZIP)
# =========================================
def create_project_zip():
    print("\n--- 📦 PROJECT BACKUP ---")
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    zip_filename = f"RecipeBook_Backup_{timestamp}"

    print(f"Compressing project from: {BASE_DIR}")
    print("Please wait...")

    try:
        # Create zip archive of the BASE_DIR
        # base_name is the path/name of the zip file to create
        # format is 'zip'
        # root_dir is the directory we want to zip up
        shutil.make_archive(os.path.join(BASE_DIR, zip_filename), 'zip', BASE_DIR)

        print(f"\n✅ SUCCESS!")
        print(f"File created: {zip_filename}.zip")
        print(f"Location: {BASE_DIR}")
        print("\n👉 To download: Go to PythonAnywhere 'Files' tab and click the download icon next to the zip.")
    except Exception as e:
        print(f"❌ Error creating backup: {e}")

    input("\nPress Enter to continue...")

# =========================================
# MAIN MENU
# =========================================
def main():
    conn = get_db()
    if not conn: return

    while True:
        print("\n" + "="*40)
        print(" 🛠️  RECIPE BOOK ADMIN CONSOLE")
        print("="*40)
        print("1. 👥 Manage Users")
        print("2. 🍳 Manage Recipes")
        print("3. 💬 Manage Comments")
        print("4. 📦 Download Project (.zip)")
        print("0. 🚪 Exit")

        choice = input("\nSelect Main Option: ").strip()

        if choice == '1': menu_users(conn)
        elif choice == '2': menu_recipes(conn)
        elif choice == '3': manage_comments_workflow(conn)
        elif choice == '4': create_project_zip()
        elif choice == '0':
            print("Exiting...")
            break
        else:
            print("Invalid option.")

    conn.close()

if __name__ == "__main__":
    main()