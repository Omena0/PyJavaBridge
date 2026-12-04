from bridge.wrappers._core import *
from bridge.wrappers.entity import Entity
from bridge.wrappers.entity import Entity
from bridge.wrappers.entity import Entity
from typing import Any
class ArmorStand(Entity):
    """ArmorStand entity with pose and equipment properties."""

    @property
    def small(self) -> bool:
        """The small value."""
        return self._call_sync("isSmall")

    @small.setter
    def small(self, value: bool) -> None:
        """Set the small value."""
        self._call_sync("setSmall", value)

    @property
    def visible(self) -> bool:
        """The visible value."""
        return not self._call_sync("isInvisible")

    @visible.setter
    def visible(self, value: bool) -> None:
        """Set the visible value."""
        self._call_sync("setInvisible", not value)

    @property
    def arms(self) -> bool:
        """The arms value."""
        return self._call_sync("hasArms")

    @arms.setter
    def arms(self, value: bool) -> None:
        """Set the arms value."""
        self._call_sync("setArms", value)

    @property
    def base_plate(self) -> bool:
        """The base plate value."""
        return self._call_sync("hasBasePlate")

    @base_plate.setter
    def base_plate(self, value: bool) -> None:
        """Set the base plate value."""
        self._call_sync("setBasePlate", value)

    @property
    def marker(self) -> bool:
        """The marker value."""
        return self._call_sync("isMarker")

    @marker.setter
    def marker(self, value: bool) -> None:
        """Set the marker value."""
        self._call_sync("setMarker", value)

    @property
    def head_pose(self) -> Any:
        """The head pose value."""
        return self._call_sync("getHeadPose")

    @head_pose.setter
    def head_pose(self, pose: Any) -> None:
        """Set the head pose value."""
        self._call_sync("setHeadPose", pose)

    @property
    def body_pose(self) -> Any:
        """The body pose value."""
        return self._call_sync("getBodyPose")

    @body_pose.setter
    def body_pose(self, pose: Any) -> None:
        """Set the body pose value."""
        self._call_sync("setBodyPose", pose)

    @property
    def left_arm_pose(self) -> Any:
        """The left arm pose value."""
        return self._call_sync("getLeftArmPose")

    @left_arm_pose.setter
    def left_arm_pose(self, pose: Any) -> None:
        """Set the left arm pose value."""
        self._call_sync("setLeftArmPose", pose)

    @property
    def right_arm_pose(self) -> Any:
        """The right arm pose value."""
        return self._call_sync("getRightArmPose")

    @right_arm_pose.setter
    def right_arm_pose(self, pose: Any) -> None:
        """Set the right arm pose value."""
        self._call_sync("setRightArmPose", pose)

    @property
    def left_leg_pose(self) -> Any:
        """The left leg pose value."""
        return self._call_sync("getLeftLegPose")

    @left_leg_pose.setter
    def left_leg_pose(self, pose: Any) -> None:
        """Set the left leg pose value."""
        self._call_sync("setLeftLegPose", pose)

    @property
    def right_leg_pose(self) -> Any:
        """The right leg pose value."""
        return self._call_sync("getRightLegPose")

    @right_leg_pose.setter
    def right_leg_pose(self, pose: Any) -> None:
        """Set the right leg pose value."""
        self._call_sync("setRightLegPose", pose)

class Villager(Entity):
    """Villager entity with profession and trade properties."""

    @property
    def profession(self) -> str:
        """The profession value."""
        return self._call_sync("getProfession")

    @profession.setter
    def profession(self, value: str) -> None:
        """Set the profession value."""
        self._call_sync("setProfession", value)

    @property
    def villager_type(self) -> str:
        """The villager type value."""
        return self._call_sync("getVillagerType")

    @villager_type.setter
    def villager_type(self, value: str) -> None:
        """Set the villager type value."""
        self._call_sync("setVillagerType", value)

    @property
    def villager_level(self) -> int:
        """The villager level value."""
        return self._call_sync("getVillagerLevel")

    @villager_level.setter
    def villager_level(self, value: int) -> None:
        """Set the villager level value."""
        self._call_sync("setVillagerLevel", value)

    @property
    def villager_experience(self) -> int:
        """The villager experience value."""
        return self._call_sync("getVillagerExperience")

    @villager_experience.setter
    def villager_experience(self, value: int) -> None:
        """Set the villager experience value."""
        self._call_sync("setVillagerExperience", value)

    @property
    def recipes(self) -> list[dict]:
        """Get the villager's trade recipes."""
        return self._call_sync("getRecipes")

    @recipes.setter
    def recipes(self, value: list[dict]) -> None:
        """Set the villager's trade recipes."""
        self._call_sync("setRecipes", value)

    @property
    def recipe_count(self) -> int:
        """Get the number of trade recipes."""
        return self._call_sync("getRecipeCount")

    def add_recipe(
            self, result: dict, ingredients: list[dict], max_uses: int = 1,
            experience_reward: bool = True, villager_experience: int = 0,
            price_multiplier: float = 0.0, demand: int = 0, special_price: int = 0,
    ) -> None:
        """Add a trade recipe to this villager.

        Args:
            result: Serialized ItemStack dict for the result item.
            ingredients: List of serialized ItemStack dicts (1-2 items).
            max_uses: Maximum number of uses before the trade locks.
            experience_reward: Whether the trade rewards experience.
            villager_experience: Experience given to the villager.
            price_multiplier: Price multiplier based on demand.
            demand: Current demand for this trade.
            special_price: Special price adjustment.
        """
        self._call("addRecipe", {
            "result": result,
            "ingredients": ingredients,
            "maxUses": max_uses,
            "experienceReward": experience_reward,
            "villagerExperience": villager_experience,
            "priceMultiplier": price_multiplier,
            "demand": demand,
            "specialPrice": special_price,
        })

    def clear_recipes(self) -> None:
        """Remove all trade recipes from this villager."""
        self._call("clearRecipes")

class ItemFrame(Entity):
    """ItemFrame entity."""

    @property
    def item(self) -> Any:
        """The item value."""
        return self._call_sync("getItem")

    @item.setter
    def item(self, value: Any) -> None:
        """Set the item value."""
        self._call_sync("setItem", value)

    @item.deleter
    def item(self) -> None:
        """Return the item at the given slot."""
        self._call("setItem", None)

    @property
    def rotation(self) -> Any:
        """The rotation value."""
        return self._call_sync("getRotation")

    @rotation.setter
    def rotation(self, value: Any) -> None:
        """Set the rotation value."""
        self._call_sync("setRotation", value)

    @property
    def fixed(self) -> bool:
        """The fixed value."""
        return self._call_sync("isFixed")

    @fixed.setter
    def fixed(self, value: bool) -> None:
        """Set the fixed value."""
        self._call_sync("setFixed", value)

    @property
    def item_drop_chance(self) -> float:
        """The item drop chance value."""
        return self._call_sync("getItemDropChance")

    @item_drop_chance.setter
    def item_drop_chance(self, value: float) -> None:
        """Set the item drop chance value."""
        self._call_sync("setItemDropChance", value)

class FallingBlock(Entity):
    """FallingBlock entity."""

    @property
    def material(self) -> Any:
        """The material value."""
        return self._call_sync("getBlockData")

    @property
    def drop_item(self) -> bool:
        """The drop item value."""
        return self._call_sync("getDropItem")

    @drop_item.setter
    def drop_item(self, value: bool) -> None:
        """Set the drop item value."""
        self._call_sync("setDropItem", value)

    @property
    def can_hurt_entities(self) -> bool:
        """The can hurt entities value."""
        return self._call_sync("canHurtEntities")

    @can_hurt_entities.setter
    def can_hurt_entities(self, value: bool) -> None:
        """Set the can hurt entities value."""
        self._call_sync("setHurtEntities", value)

    @property
    def damage_per_block(self) -> float:
        """The damage per block value."""
        return self._call_sync("getDamagePerBlock")

    @damage_per_block.setter
    def damage_per_block(self, value: float) -> None:
        """Set the damage per block value."""
        self._call_sync("setDamagePerBlock", value)

    @property
    def max_damage(self) -> int:
        """The max damage value."""
        return self._call_sync("getMaxDamage")

    @max_damage.setter
    def max_damage(self, value: int) -> None:
        """Set the max damage value."""
        self._call_sync("setMaxDamage", value)

class AreaEffectCloud(Entity):
    """AreaEffectCloud entity with radius and effect properties."""

    @property
    def radius(self) -> float:
        """The radius value."""
        return self._call_sync("getRadius")

    @radius.setter
    def radius(self, value: float) -> None:
        """Set the radius value."""
        self._call_sync("setRadius", value)

    @property
    def color(self) -> Any:
        """The color value."""
        return self._call_sync("getColor")

    @color.setter
    def color(self, value: Any) -> None:
        """Set the color value."""
        self._call_sync("setColor", value)

    @property
    def duration(self) -> int:
        """The duration value."""
        return self._call_sync("getDuration")

    @duration.setter
    def duration(self, ticks: int) -> None:
        """Set the duration value."""
        self._call_sync("setDuration", ticks)

    @property
    def wait_time(self) -> int:
        """The wait time value."""
        return self._call_sync("getWaitTime")

    @wait_time.setter
    def wait_time(self, ticks: int) -> None:
        """Set the wait time value."""
        self._call_sync("setWaitTime", ticks)

    @property
    def radius_on_use(self) -> float:
        """The radius on use value."""
        return self._call_sync("getRadiusOnUse")

    @radius_on_use.setter
    def radius_on_use(self, value: float) -> None:
        """Set the radius on use value."""
        self._call_sync("setRadiusOnUse", value)

    @property
    def radius_per_tick(self) -> float:
        """The radius per tick value."""
        return self._call_sync("getRadiusPerTick")

    @radius_per_tick.setter
    def radius_per_tick(self, value: float) -> None:
        """Set the radius per tick value."""
        self._call_sync("setRadiusPerTick", value)

    @property
    def particle(self) -> Any:
        """The particle value."""
        return self._call_sync("getParticle")

    @particle.setter
    def particle(self, value: Any) -> None:
        """Set the particle value."""
        self._call_sync("setParticle", value)

