from abc import ABC, abstractmethod

class Clonable(ABC):
    @abstractmethod
    def clone(self):
        pass

class NPC(Clonable):
    # Simulate expensive initialization (database calls, calculations, etc.)
    def __init__(self, name, health, attack, defense):
        self.name = name
        self.health = health
        self.attack = attack
        self.defense = defense

    # Copy constructor equivalent
    def __copy__(self):
        print(f"Cloning NPC '{self.name}'")
        return NPC.__new_from_copy(self)

    @classmethod
    def __new_from_copy(cls, other):
        """Create a new NPC by copying an existing NPC."""
        obj = cls.__new__(cls)
        obj.name = other.name
        obj.health = other.health
        obj.attack = other.attack
        obj.defense = other.defense
        return obj

    def clone(self):
        return self.__copy__()

    def describe(self):
        print(
            f"NPC {self.name} "
            f"[HP={self.health} ATK={self.attack} DEF={self.defense}]"
        )

    # Setters to modify cloned objects
    def set_name(self, name):
        self.name = name

    def set_health(self, health):
        self.health = health

    def set_attack(self, attack):
        self.attack = attack

    def set_defense(self, defense):
        self.defense = defense

def main():
    # 1. Build one expensive template
    alien = NPC("Alien", 100, 100, 100)

    # 2. Clone and customize as needed
    alien_copied = alien.clone()
    alien_copied.describe()

    alien_copied2 = alien.clone()
    alien_copied2.set_name("Powerful Alien")
    alien_copied2.set_health(500)
    alien_copied2.describe()

if __name__ == "__main__":
    main()