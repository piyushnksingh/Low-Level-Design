class Database:
    def __init__(self):
        self.records = {}

    # Insert a record
    def insert(self, key, value):
        self.records[key] = value
        print(f"Inserted: {key} = {value}")

    # Update a record
    def update(self, key, value):
        if key in self.records:
            self.records[key] = value
            print(f"Updated: {key} = {value}")
        else:
            print(f"Key not found for update: {key}")

    # Delete a record
    def remove(self, key):
        if key in self.records:
            del self.records[key]
            print(f"Deleted: {key}")
        else:
            print(f"Key not found for deletion: {key}")

    # Create memento - Save current state
    def create_memento(self):
        print("Creating database backup...")
        return DatabaseMemento(self.records)

    # Restore from memento - Rollback to saved state
    def restore_from_memento(self, memento):
        self.records = memento.get_state()
        print("Database restored from backup!")

    # Display current database state
    def display_records(self):
        print("\n--- Current Database State ---")

        if not self.records:
            print("Database is empty")
        else:
            for key, value in self.records.items():
                print(f"{key} = {value}")

        print("-----------------------------\n")

class DatabaseMemento:
    def __init__(self, db_data):
        self._data = db_data.copy()

    def get_state(self):
        return self._data.copy()

# Caretaker - Manages the memento (transaction manager)
class TransactionManager:
    def __init__(self):
        self.backup = None

    # Begin transaction - create backup
    def begin_transaction(self, db):
        print("=== BEGIN TRANSACTION ===")

        self.backup = db.create_memento()

    # Commit transaction - discard backup
    def commit_transaction(self):
        print("=== COMMIT TRANSACTION ===")

        self.backup = None

        print("Transaction committed successfully!")

    # Rollback transaction - restore from backup
    def rollback_transaction(self, db):
        print("=== ROLLBACK TRANSACTION ===")

        if self.backup:
            db.restore_from_memento(self.backup)
            self.backup = None

            print("Transaction rolled back!")
        else:
            print("No backup available for rollback!")


def main():
    db = Database()
    tx_mgr = TransactionManager()

    tx_mgr.begin_transaction(db)
    db.insert("user1", "Aditya")
    db.insert("user2", "Rohit")
    tx_mgr.commit_transaction()
    db.display_records()

    # Failed scenario
    tx_mgr.begin_transaction(db)
    db.insert("user3", "Saurav")
    db.insert("user4", "Manish")
    db.display_records()

    # Some error -> Rollback
    print("ERROR: Something went wrong during transaction!")
    tx_mgr.rollback_transaction(db)
    db.display_records()

if __name__ == "__main__":
    main()