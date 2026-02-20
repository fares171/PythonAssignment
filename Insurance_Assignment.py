"""
Insurance pricing validator and fixer
=====================================
Checks if insurance product prices follow business rules and fixes any problems.
"""

from typing import Dict, List, Tuple, Optional, Union, Any

# Business rules
PRODUCT_TYPES = ["mtpl", "limited_casco", "casco"]
VARIANT_TYPES = ["compact", "basic", "comfort", "premium"]
DEDUCTIBLE_AMOUNTS = [100, 200, 500]

# Price adjustment rules
DEDUCTIBLE_DISCOUNTS = {
    100: 0,    # baseline
    200: 10,   # 10% cheaper
    500: 20,   # 20% cheaper
}

VARIANT_PRICE_INCREASE = 0.07  # 7% per tier
VARIANT_TIERS = {
    "compact": 0,
    "basic": 0,
    "comfort": 1,
    "premium": 2,
}


def split_price_key(key: str) -> Optional[Dict[str, Union[str, int, None]]]:
    """
    Split a price key like "limited_casco_comfort_200" into its parts.
    
    Args:
        key: The price key string
        
    Returns:
        Dictionary with product, variant, deductible or None if invalid
    """
    # Handle MTPL (simplest case)
    if key == "mtpl":
        return {
            "product": "mtpl",
            "variant": None,
            "deductible": None,
        }
    
    # Check for limited_casco and casco products
    for product in ["limited_casco", "casco"]:
        if key.startswith(product + "_"):
            # Remove product prefix and split
            remaining = key[len(product) + 1:]
            parts = remaining.rsplit("_", 1)
            
            if len(parts) == 2:
                variant_name, deductible_text = parts
                
                # Validate variant and deductible
                if (variant_name in VARIANT_TYPES and 
                    deductible_text.isdigit() and 
                    int(deductible_text) in DEDUCTIBLE_AMOUNTS):
                    
                    return {
                        "product": product,
                        "variant": variant_name,
                        "deductible": int(deductible_text),
                    }
    
    return None


def find_price_violations(prices: Dict[str, float]) -> List[str]:
    """
    Find prices that break the business rules.
    
    Args:
        prices: Dictionary of price keys to values
        
    Returns:
        List of violation descriptions
    """
    problems = []
    
    # Parse all prices first
    price_info = {}
    for key, price in prices.items():
        info = split_price_key(key)
        if info:
            price_info[key] = {
                "price": price,
                "product": info["product"],
                "variant": info["variant"],
                "deductible": info["deductible"]
            }
        else:
            problems.append(f"Invalid key format: '{key}'")
    
    # Rule 1: MTPL should be cheapest
    if "mtpl" in price_info:
        mtpl_price = price_info["mtpl"]["price"]
        for key, info in price_info.items():
            if key != "mtpl" and info["price"] <= mtpl_price:
                problems.append(
                    f"{key} (€{info['price']:.2f}) costs the same or less than MTPL (€{mtpl_price:.2f})"
                )
    
    # Rule 2: Limited Casco < Casco (same variant/deductible)
    for key, info in price_info.items():
        if info["product"] == "limited_casco" and info["variant"]:
            casco_key = f"casco_{info['variant']}_{info['deductible']}"
            if casco_key in price_info:
                if info["price"] >= price_info[casco_key]["price"]:
                    problems.append(
                        f"{key} (€{info['price']:.2f}) should cost less than "
                        f"{casco_key} (€{price_info[casco_key]['price']:.2f})"
                    )
    
    # Rule 3: Variant ordering (compact/basic < comfort < premium)
    # Group by product and deductible
    variant_groups = {}
    for key, info in price_info.items():
        if info["product"] in ["limited_casco", "casco"] and info["variant"]:
            group = (info["product"], info["deductible"])
            if group not in variant_groups:
                variant_groups[group] = {}
            variant_groups[group][info["variant"]] = (key, info["price"])
    
    for (product, deductible), variants in variant_groups.items():
        # Get entry level prices (compact and basic)
        entry_prices = []
        for entry in ["compact", "basic"]:
            if entry in variants:
                entry_prices.append(variants[entry][1])
        
        # Check comfort vs entry level
        if entry_prices and "comfort" in variants:
            min_entry = min(entry_prices)
            comfort_key, comfort_price = variants["comfort"]
            if comfort_price <= min_entry:
                problems.append(
                    f"{comfort_key} (€{comfort_price:.2f}) should cost more than "
                    f"entry level (€{min_entry:.2f})"
                )
        
        # Check premium vs comfort
        if "comfort" in variants and "premium" in variants:
            comfort_price = variants["comfort"][1]
            premium_key, premium_price = variants["premium"]
            if premium_price <= comfort_price:
                problems.append(
                    f"{premium_key} (€{premium_price:.2f}) should cost more than "
                    f"{variants['comfort'][0]} (€{comfort_price:.2f})"
                )
    
    # Rule 4: Deductible ordering (higher deductible = lower price)
    # Group by product and variant
    deductible_groups = {}
    for key, info in price_info.items():
        if info["product"] in ["limited_casco", "casco"] and info["variant"]:
            group = (info["product"], info["variant"])
            if group not in deductible_groups:
                deductible_groups[group] = {}
            deductible_groups[group][info["deductible"]] = (key, info["price"])
    
    for (product, variant), deductibles in deductible_groups.items():
        sorted_deds = sorted(deductibles.keys())
        for i in range(len(sorted_deds) - 1):
            lower_ded = sorted_deds[i]      # lower deductible = higher price
            higher_ded = sorted_deds[i + 1]  # higher deductible = lower price
            
            price_lower = deductibles[lower_ded][1]
            price_higher = deductibles[higher_ded][1]
            
            if price_lower <= price_higher:
                problems.append(
                    f"{deductibles[lower_ded][0]} (€{price_lower:.2f}) should cost more than "
                    f"{deductibles[higher_ded][0]} (€{price_higher:.2f})"
                )
    
    return problems


def fix_price_problems(prices: Dict[str, float]) -> Tuple[Dict[str, float], List[str]]:
    """
    Fix pricing problems using business rules.
    
    Args:
        prices: Dictionary of price keys to values
        
    Returns:
        Tuple of (fixed_prices, list_of_explanations)
    """
    fixed = prices.copy()
    changes = []
    
    # First, fix deductible relationships
    # Group by product and variant
    deductible_groups = {}
    for key, price in fixed.items():
        parts = split_price_key(key)
        if parts and parts["variant"]:
            group = (parts["product"], parts["variant"])
            if group not in deductible_groups:
                deductible_groups[group] = {}
            deductible_groups[group][parts["deductible"]] = (key, price)
    
    for (product, variant), deductibles in deductible_groups.items():
        if 100 in deductibles:
            base_price = deductibles[100][1]
            base_key = deductibles[100][0]
            
            # Calculate expected prices (rounded to 2 decimals)
            expected = {
                100: base_price,
                200: round(base_price * 0.90, 2),
                500: round(base_price * 0.80, 2),
            }
            
            # Fix 200€ deductible
            if 200 in deductibles:
                current_key, current_price = deductibles[200]
                if current_price >= base_price or abs(current_price - expected[200]) > 1:
                    fixed[current_key] = expected[200]
                    changes.append(
                        f"{current_key}: €{current_price:.2f} → €{expected[200]:.2f} "
                        f"(10% less than {base_key})"
                    )
            
            # Fix 500€ deductible
            if 500 in deductibles:
                current_key, current_price = deductibles[500]
                price_200 = fixed.get(deductibles.get(200, (None, None))[0], float('inf'))
                
                if current_price >= price_200 or abs(current_price - expected[500]) > 1:
                    fixed[current_key] = expected[500]
                    changes.append(
                        f"{current_key}: €{current_price:.2f} → €{expected[500]:.2f} "
                        f"(20% less than {base_key})"
                    )
    
    # Second, fix variant relationships
    # Group by product and deductible
    variant_groups = {}
    for key, price in fixed.items():
        parts = split_price_key(key)
        if parts and parts["variant"]:
            group = (parts["product"], parts["deductible"])
            if group not in variant_groups:
                variant_groups[group] = {}
            variant_groups[group][parts["variant"]] = (key, price)
    
    for (product, deductible), variants in variant_groups.items():
        # Find entry level price
        entry_variants = [v for v in ["compact", "basic"] if v in variants]
        if entry_variants:
            entry_prices = [variants[v][1] for v in entry_variants]
            base_price = min(entry_prices)
            
            # Fix comfort
            if "comfort" in variants:
                comfort_key, comfort_price = variants["comfort"]
                expected_comfort = round(base_price * 1.07, 2)
                
                if comfort_price <= base_price or abs(comfort_price - expected_comfort) > 1:
                    fixed[comfort_key] = expected_comfort
                    changes.append(
                        f"{comfort_key}: €{comfort_price:.2f} → €{expected_comfort:.2f} "
                        f"(7% more than entry level)"
                    )
            
            # Fix premium
            if "premium" in variants:
                premium_key, premium_price = variants["premium"]
                expected_premium = round(base_price * 1.14, 2)
                
                comfort_price = fixed.get(variants.get("comfort", (None, None))[0], float('inf'))
                if premium_price <= comfort_price or abs(premium_price - expected_premium) > 1:
                    fixed[premium_key] = expected_premium
                    changes.append(
                        f"{premium_key}: €{premium_price:.2f} → €{expected_premium:.2f} "
                        f"(14% more than entry level)"
                    )
    
    # Third, fix product relationships (Casco > Limited Casco)
    for key in list(fixed.keys()):
        if key.startswith("limited_casco"):
            # Construct matching casco key
            parts = key.split("_", 2)
            if len(parts) == 3:
                casco_key = f"casco_{parts[1]}_{parts[2]}"
                
                if casco_key in fixed:
                    limited_price = fixed[key]
                    casco_price = fixed[casco_key]
                    
                    if casco_price <= limited_price:
                        new_price = round(limited_price * 1.05, 2)
                        fixed[casco_key] = new_price
                        changes.append(
                            f"{casco_key}: €{casco_price:.2f} → €{new_price:.2f} "
                            f"(must cost more than {key})"
                        )
    
    # Finally, ensure everything costs more than MTPL
    if "mtpl" in fixed:
        mtpl_price = fixed["mtpl"]
        for key in list(fixed.keys()):
            if key != "mtpl" and fixed[key] <= mtpl_price:
                new_price = round(mtpl_price * 1.05, 2)
                changes.append(
                    f"{key}: €{fixed[key]:.2f} → €{new_price:.2f} "
                    f"(must cost more than MTPL)"
                )
                fixed[key] = new_price
    
    return fixed, changes


def check_and_fix_prices(prices: Dict[str, float]) -> Dict[str, Any]:
    """
    Main function: validate prices and fix any problems.
    
    Args:
        prices: Dictionary of price keys to values
        
    Returns:
        Dictionary with problems, fixed prices, and explanations
    """
    problems = find_price_violations(prices)
    fixed_prices, explanations = fix_price_problems(prices)
    
    return {
        "problems": problems,
        "fixed_prices": fixed_prices,
        "fixes_applied": explanations,
    }


# Test data
test_prices = {
    "mtpl": 400,
    "limited_casco_compact_100": 820,
    "limited_casco_compact_200": 760,
    "limited_casco_compact_500": 650,
    "limited_casco_basic_100": 900,
    "limited_casco_basic_200": 780,
    "limited_casco_basic_500": 600,
    "limited_casco_comfort_100": 950,
    "limited_casco_comfort_200": 870,
    "limited_casco_comfort_500": 720,
    "limited_casco_premium_100": 1100,
    "limited_casco_premium_200": 980,
    "limited_casco_premium_500": 800,
    "casco_compact_100": 750,
    "casco_compact_200": 700,
    "casco_compact_500": 620,
    "casco_basic_100": 830,
    "casco_basic_200": 760,
    "casco_basic_500": 650,
    "casco_comfort_100": 900,
    "casco_comfort_200": 820,
    "casco_comfort_500": 720,
    "casco_premium_100": 1050,
    "casco_premium_200": 950,
    "casco_premium_500": 780,
}


if __name__ == "__main__":
    result = check_and_fix_prices(test_prices)
    
    print("=" * 60)
    print("PROBLEMS FOUND")
    print("=" * 60)
    if result["problems"]:
        for p in result["problems"]:
            print(f"  • {p}")
    else:
        print("  No problems found!")
    
    print("\n" + "=" * 60)
    print("FIXES APPLIED")
    print("=" * 60)
    if result["fixes_applied"]:
        for fix in result["fixes_applied"]:
            print(f"  → {fix}")
    else:
        print("  No fixes needed.")
    
    print("\n" + "=" * 60)
    print("FIXED PRICES")
    print("=" * 60)
    for key, price in result["fixed_prices"].items():
        original = test_prices[key]
        if price != original:
            print(f"  ✏️ {key}: €{original:.2f} → €{price:.2f}")
        else:
            print(f"     {key}: €{price:.2f}")