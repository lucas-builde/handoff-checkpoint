from dataclasses import dataclass


@dataclass
class Item:
    price: float
    qty: int = 1


def invoice_total(items):
    # 按行取整后再求和
    return sum(round(i.price * i.qty, 2) for i in items)


def refund(items, refunded):
    paid = invoice_total(items)
    kept = invoice_total([i for i in items if i not in refunded])
    return round(paid - kept, 2)
