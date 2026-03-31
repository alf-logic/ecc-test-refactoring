"""Domain models for order processing."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum


class OrderStatus(StrEnum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    SHIPPED = "shipped"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"
    REFUNDED = "refunded"


class CustomerTier(StrEnum):
    STANDARD = "standard"
    PREMIUM = "premium"
    VIP = "vip"


@dataclass(frozen=True)
class OrderItem:
    product_id: str
    name: str
    unit_price: float
    quantity: int
    weight_kg: float


@dataclass(frozen=True)
class ShippingAddress:
    country: str
    state: str
    zip_code: str
    is_po_box: bool


@dataclass(frozen=True)
class OrderResult:
    subtotal: float
    discount_amount: float
    tax_amount: float
    shipping_cost: float
    total: float
    status: OrderStatus
    warnings: list[str] = field(default_factory=list)
