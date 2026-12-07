"""保有用途と在庫鮮度の見直しルール。"""
import warnings
from datetime import date, datetime


def capacity_items(items):
    """自宅・補助用を別枠にし、未分類は保守的に主力へ仮計上する。"""
    return [i for i in items if i.get("capacity_role") not in {"home", "auxiliary"}]


def warn_stale_inventory(items, today, valid_days):
    """在庫期限超過はデータ不正ではなく再確認の警告にする。"""
    for item in items:
        if item.get("tier") != "一軍":
            continue
        value = item.get("availability", {}).get("checked_at")
        if isinstance(value, datetime):
            checked = value.date()
        elif isinstance(value, date):
            checked = value
        else:
            checked = date.fromisoformat(value)
        age = (today - checked).days
        if age < 0:
            raise ValueError(f"[{item.get('id')}] 在庫確認日が未来です: {checked}")
        availability = item.get("availability", {})
        hold = availability.get("hold_until")
        if hold is not None:
            if not str(availability.get("hold_reason") or "").strip():
                raise ValueError(f"[{item.get('id')}] 保留理由が必要です")
            if isinstance(hold, datetime):
                hold_date = hold.date()
            elif isinstance(hold, date):
                hold_date = hold
            else:
                hold_date = date.fromisoformat(hold)
            # 再確認日は保留に含めない。元の確認日を更新せず鮮度を保持する。
            if today < hold_date:
                continue
        if age > valid_days:
            warnings.warn(
                f"[{item.get('id')}] {item.get('name', '')}: 在庫確認から{age}日。"
                "価格・在庫を再確認し、確認できなければ二軍へ変更を検討してください。",
                UserWarning,
                stacklevel=2,
            )
