def final_price(amount: int) -> int:
    if amount <= 0:
        raise ValueError("Amount must be positive")
    if amount >= 6000:
        return amount * 95 // 100
    return amount
