"""
Pathfinder 1e Reference Library routes.
"""
from fastapi import APIRouter, Query
from typing import Optional, List, Dict, Any

from app.data.pathfinder_srd import SPELLS, FEATS, EQUIPMENT, MONSTERS

router = APIRouter()


def filter_spells(
    spells: List[Dict[str, Any]],
    search: Optional[str] = None,
    school: Optional[str] = None,
    level: Optional[int] = None,
    class_name: Optional[str] = None
) -> List[Dict[str, Any]]:
    """Filter spells based on search criteria."""
    results = spells

    if search:
        search_lower = search.lower()
        results = [s for s in results if search_lower in s["name"].lower()]

    if school:
        school_lower = school.lower()
        results = [s for s in results if school_lower in s["school"].lower()]

    if level is not None:
        results = [s for s in results if s["level"] == level]

    if class_name:
        class_lower = class_name.lower()
        results = [
            s for s in results
            if any(class_lower in c.lower() for c in s["class_levels"].keys())
        ]

    return results


def filter_feats(
    feats: List[Dict[str, Any]],
    search: Optional[str] = None,
    feat_type: Optional[str] = None
) -> List[Dict[str, Any]]:
    """Filter feats based on search criteria."""
    results = feats

    if search:
        search_lower = search.lower()
        results = [f for f in results if search_lower in f["name"].lower()]

    if feat_type:
        type_lower = feat_type.lower()
        results = [f for f in results if type_lower in f["type"].lower()]

    return results


def filter_equipment(
    equipment: List[Dict[str, Any]],
    search: Optional[str] = None,
    category: Optional[str] = None
) -> List[Dict[str, Any]]:
    """Filter equipment based on search criteria."""
    results = equipment

    if search:
        search_lower = search.lower()
        results = [e for e in results if search_lower in e["name"].lower()]

    if category:
        category_lower = category.lower()
        results = [e for e in results if category_lower in e["category"].lower()]

    return results


def filter_monsters(
    monsters: List[Dict[str, Any]],
    search: Optional[str] = None,
    cr_min: Optional[float] = None,
    cr_max: Optional[float] = None,
    creature_type: Optional[str] = None
) -> List[Dict[str, Any]]:
    """Filter monsters based on search criteria."""
    results = monsters

    if search:
        search_lower = search.lower()
        results = [m for m in results if search_lower in m["name"].lower()]

    if cr_min is not None:
        results = [m for m in results if m["cr"] >= cr_min]

    if cr_max is not None:
        results = [m for m in results if m["cr"] <= cr_max]

    if creature_type:
        type_lower = creature_type.lower()
        results = [m for m in results if type_lower in m["type"].lower()]

    return results


@router.get("/spells")
async def get_spells(
    search: Optional[str] = Query(None, description="Search by spell name"),
    school: Optional[str] = Query(None, description="Filter by school (Evocation, Conjuration, etc.)"),
    level: Optional[int] = Query(None, description="Filter by spell level (0-9)", ge=0, le=9),
    class_name: Optional[str] = Query(None, description="Filter by class (Wizard, Cleric, etc.)")
):
    """
    Search Pathfinder 1e spells.

    Returns spells matching the search criteria. All filters are optional and case-insensitive.
    """
    results = filter_spells(SPELLS, search, school, level, class_name)
    return {
        "spells": results,
        "count": len(results)
    }


@router.get("/feats")
async def get_feats(
    search: Optional[str] = Query(None, description="Search by feat name"),
    type: Optional[str] = Query(None, description="Filter by feat type (Combat, Metamagic, General, etc.)")
):
    """
    Search Pathfinder 1e feats.

    Returns feats matching the search criteria. All filters are optional and case-insensitive.
    """
    results = filter_feats(FEATS, search, type)
    return {
        "feats": results,
        "count": len(results)
    }


@router.get("/equipment")
async def get_equipment(
    search: Optional[str] = Query(None, description="Search by item name"),
    category: Optional[str] = Query(None, description="Filter by category (Weapon, Armor, Shield, Gear, etc.)")
):
    """
    Search Pathfinder 1e equipment.

    Returns equipment matching the search criteria. All filters are optional and case-insensitive.
    """
    results = filter_equipment(EQUIPMENT, search, category)
    return {
        "equipment": results,
        "count": len(results)
    }


@router.get("/monsters")
async def get_monsters(
    search: Optional[str] = Query(None, description="Search by monster name"),
    cr_min: Optional[float] = Query(None, description="Minimum CR (Challenge Rating)", ge=0),
    cr_max: Optional[float] = Query(None, description="Maximum CR (Challenge Rating)", ge=0),
    type: Optional[str] = Query(None, description="Filter by creature type (Humanoid, Undead, Animal, etc.)")
):
    """
    Search Pathfinder 1e monsters.

    Returns monsters matching the search criteria. All filters are optional and case-insensitive.
    """
    results = filter_monsters(MONSTERS, search, cr_min, cr_max, type)
    return {
        "monsters": results,
        "count": len(results)
    }
