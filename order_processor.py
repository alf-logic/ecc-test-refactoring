"""Order processing module with a monolithic processing function."""

from __future__ import annotations

from models import CustomerTier, OrderItem, OrderResult, OrderStatus, ShippingAddress

# Coupon registry: code -> (type, value, expired)
COUPON_REGISTRY: dict[str, tuple[str, float, bool]] = {
    "SAVE10": ("percent", 10.0, False),
    "SAVE20": ("percent", 20.0, False),
    "FLAT5": ("fixed", 5.0, False),
    "FLAT15": ("fixed", 15.0, False),
    "FREESHIP": ("free_shipping", 0.0, False),
    "OLD50": ("percent", 50.0, True),
}

# State tax rates
STATE_TAX_RATES: dict[str, float] = {
    "CA": 0.0725,
    "NY": 0.08,
    "TX": 0.0625,
    "FL": 0.06,
    "WA": 0.065,
    "OR": 0.0,
    "NH": 0.0,
    "DE": 0.0,
    "MT": 0.0,
    "AK": 0.0,
}

DEFAULT_TAX_RATE: float = 0.05


def process_order(
    items: list[OrderItem],
    address: ShippingAddress,
    customer_tier: CustomerTier,
    coupon_code: str | None = None,
    is_gift: bool = False,
) -> OrderResult:
    """Process an order from start to finish, applying discounts, taxes, and
    shipping costs based on items, customer tier, address, and optional
    coupon code.

    Args:
        items: List of items in the order. Must not be empty.
        address: The shipping destination.
        customer_tier: The customer's loyalty tier.
        coupon_code: An optional coupon code to apply.
        is_gift: Whether the order should include gift wrapping.

    Returns:
        An OrderResult with the full cost breakdown and status.

    Raises:
        ValueError: If items is empty, any item has a negative price, or
            any item has a non-positive quantity.
    """
    # --- Input validation ---
    if not items:
        raise ValueError("order must contain at least one item")
    for item in items:
        if item.unit_price < 0:
            raise ValueError(f"item '{item.name}' has a negative unit price")
        if item.quantity <= 0:
            raise ValueError(f"item '{item.name}' has a non-positive quantity")

    # --- Subtotal calculation with quantity discounts ---
    subtotal: float = 0.0
    for item in items:
        item_total: float = item.unit_price * item.quantity
        if item.quantity >= 10:
            item_total *= 0.85
        elif item.quantity >= 3:
            item_total *= 0.95
        subtotal += item_total
    subtotal = round(subtotal, 2)

    # --- Coupon processing ---
    coupon_discount: float = 0.0
    free_shipping: bool = False
    coupon_warnings: list[str] = []
    if coupon_code is not None:
        coupon_upper: str = coupon_code.strip().upper()
        if coupon_upper in COUPON_REGISTRY:
            coupon_type: str = COUPON_REGISTRY[coupon_upper][0]
            coupon_value: float = COUPON_REGISTRY[coupon_upper][1]
            coupon_expired: bool = COUPON_REGISTRY[coupon_upper][2]
            if coupon_expired:
                coupon_warnings.append(f"coupon '{coupon_code}' is expired")
            elif coupon_type == "percent":
                coupon_discount = round(subtotal * coupon_value / 100, 2)
            elif coupon_type == "fixed":
                coupon_discount = min(coupon_value, subtotal)
            elif coupon_type == "free_shipping":
                free_shipping = True
        else:
            coupon_warnings.append(f"coupon '{coupon_code}' is not recognized")

    after_coupon: float = subtotal - coupon_discount

    # --- Customer tier discounts ---
    tier_discount: float = 0.0
    if customer_tier == CustomerTier.PREMIUM:
        tier_discount = round(after_coupon * 0.05, 2)
    elif customer_tier == CustomerTier.VIP:
        tier_discount = round(after_coupon * 0.10, 2)

    total_discount: float = round(coupon_discount + tier_discount, 2)
    after_discounts: float = round(subtotal - total_discount, 2)

    # --- Tax calculation by state ---
    if address.country.upper() != "US":
        tax_rate: float = 0.0
    elif address.state.upper() in STATE_TAX_RATES:
        tax_rate = STATE_TAX_RATES[address.state.upper()]
    else:
        tax_rate = DEFAULT_TAX_RATE

    tax_amount: float = round(after_discounts * tax_rate, 2)

    # --- Shipping cost calculation ---
    total_weight: float = sum(item.weight_kg * item.quantity for item in items)
    if free_shipping:
        shipping_cost: float = 0.0
    elif total_weight <= 1.0:
        shipping_cost = 5.99
    elif total_weight <= 5.0:
        shipping_cost = 9.99
    elif total_weight <= 20.0:
        shipping_cost = 14.99
    else:
        shipping_cost = 14.99 + (total_weight - 20.0) * 0.75

    if address.is_po_box and not free_shipping:
        shipping_cost += 3.00

    if address.country.upper() != "US" and not free_shipping:
        shipping_cost += 15.00

    if after_discounts >= 100.0 and not free_shipping and address.country.upper() == "US":
        shipping_cost = 0.0

    shipping_cost = round(shipping_cost, 2)

    # --- Gift wrapping ---
    gift_surcharge: float = 0.0
    if is_gift:
        gift_surcharge = 4.99 + len(items) * 1.50

    # --- Final assembly ---
    total: float = round(after_discounts + tax_amount + shipping_cost + gift_surcharge, 2)

    warnings: list[str] = list(coupon_warnings)
    if len(items) > 20:
        warnings.append("large order: more than 20 items")
    if total_weight > 30.0:
        warnings.append("heavy shipment: over 30 kg")
    if address.country.upper() != "US":
        warnings.append("international shipping: delivery times may vary")
    if total > 500.0:
        warnings.append("high-value order: signature required on delivery")

    return OrderResult(
        subtotal=subtotal,
        discount_amount=total_discount,
        tax_amount=tax_amount,
        shipping_cost=shipping_cost,
        total=total,
        status=OrderStatus.CONFIRMED,
        warnings=warnings,
    )
