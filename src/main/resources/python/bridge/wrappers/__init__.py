"""PyJavaBridge wrappers — all ProxyBase subclasses that mirror Bukkit/Paper objects."""
from __future__ import annotations

from bridge.wrappers._core import *

from bridge.wrappers.attribute import Attribute
from bridge.wrappers.block import Block
from bridge.wrappers.block import BlockData
from bridge.wrappers.block import BlockState
from bridge.wrappers.block import ChestState
from bridge.wrappers.block import FurnaceState
from bridge.wrappers.block import HopperState
from bridge.wrappers.block import SignState
from bridge.wrappers.block import SignBackState
from bridge.wrappers.block import BlockSnapshot
from bridge.wrappers.book_builder import BookBuilder
from bridge.wrappers.boss_bar import BossBar
from bridge.wrappers.chat import ChatFacade
from bridge.wrappers.chunk import Chunk
from bridge.wrappers.datapack import Datapack
from bridge.wrappers.dimension import Dimension
from bridge.wrappers.entity import Entity
from bridge.wrappers.entity import LivingEntity
from bridge.wrappers.entity import Damageable
from bridge.wrappers.entity import Mob
from bridge.wrappers.entity import Creature
from bridge.wrappers.entity import Animals
from bridge.wrappers.entity import Ageable
from bridge.wrappers.entity import Tameable
from bridge.wrappers.entity_subtypes import ArmorStand
from bridge.wrappers.entity_subtypes import Villager
from bridge.wrappers.entity_subtypes import ItemFrame
from bridge.wrappers.entity_subtypes import FallingBlock
from bridge.wrappers.entity_subtypes import AreaEffectCloud
from bridge.wrappers.event import Event
from bridge.wrappers.inventory import Inventory
from bridge.wrappers.item import Item
from bridge.wrappers.item import ItemMeta
from bridge.wrappers.item import SkullMeta
from bridge.wrappers.item import BookMeta
from bridge.wrappers.item import PotionMeta
from bridge.wrappers.item import BannerMeta
from bridge.wrappers.item import FireworkMeta
from bridge.wrappers.item import MapMeta
from bridge.wrappers.item import ItemMetaFactory
from bridge.wrappers.item_builder import ItemBuilder
from bridge.wrappers.location import Location
from bridge.wrappers.player import Player
from bridge.wrappers.player import OfflinePlayer
from bridge.wrappers.player import PlayerProfile
from bridge.wrappers.player import BanList
from bridge.wrappers.player import Whitelist
from bridge.wrappers.potion import Potion
from bridge.wrappers.recipe import Recipe
from bridge.wrappers.recipe import LootTable
from bridge.wrappers.scoreboard import Scoreboard
from bridge.wrappers.scoreboard import Team
from bridge.wrappers.scoreboard import Objective
from bridge.wrappers.scoreboard import Advancement
from bridge.wrappers.scoreboard import AdvancementProgress
from bridge.wrappers.server import Server
from bridge.wrappers.reflect import ReflectFacade
from bridge.wrappers.text_component import TextComponent
from bridge.wrappers.vector import Vector
from bridge.wrappers.world import World
from bridge.wrappers.world import Firework
from bridge.wrappers.world import FireworkEffect
from bridge.wrappers.world import Effect
from bridge.wrappers.world_time import WorldTime

__all__ = [
    "Attribute",
    "Block",
    "BlockData",
    "BlockState",
    "ChestState",
    "FurnaceState",
    "HopperState",
    "SignState",
    "SignBackState",
    "BlockSnapshot",
    "BookBuilder",
    "BossBar",
    "ChatFacade",
    "Chunk",
    "Datapack",
    "Dimension",
    "Entity",
    "LivingEntity",
    "Damageable",
    "Mob",
    "Creature",
    "Animals",
    "Ageable",
    "Tameable",
    "ArmorStand",
    "Villager",
    "ItemFrame",
    "FallingBlock",
    "AreaEffectCloud",
    "Event",
    "Inventory",
    "Item",
    "ItemMeta",
    "SkullMeta",
    "BookMeta",
    "PotionMeta",
    "BannerMeta",
    "FireworkMeta",
    "MapMeta",
    "ItemMetaFactory",
    "ItemBuilder",
    "Location",
    "Player",
    "OfflinePlayer",
    "PlayerProfile",
    "BanList",
    "Whitelist",
    "Potion",
    "Recipe",
    "LootTable",
    "Scoreboard",
    "Team",
    "Objective",
    "Advancement",
    "AdvancementProgress",
    "Server",
    "ReflectFacade",
    "TextComponent",
    "Vector",
    "World",
    "Firework",
    "FireworkEffect",
    "Effect",
    "WorldTime",
    "server",
    "chat",
    "reflect",
]

# Module-level instances
server = Server(target="server")
chat = ChatFacade(target="chat")
reflect = ReflectFacade(target="reflect")
