"""生存連絡（変数 HB）の経過時間から Surface の状態を判定する。口座・認証情報は扱わない。"""
import json, os
from datetime import datetime, timedelta, timezone

JST = timezone(timedelta(hours=9))
WARN_MIN, CRIT_MIN, PENDING_MIN = 10, 30, 30


def parse(value):
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None


def jst(value):
    v = value.astimezone(JST)
    return f"{v.month}/{v.day} {v.hour}:{v.minute:02d}"


def decide(hb: dict, state: dict, now: datetime, simulate: str = ""):
    at = parse(hb.get("at"))
    age = (now - at).total_seconds() / 60 if at else 10**6
    if simulate:
        age = float(simulate)
        at = now - timedelta(minutes=age)
    planned = parse(hb.get("planned_until"))
    if planned and now < planned + timedelta(minutes=10):
        level = "planned"
    else:
        level = "ok" if age < WARN_MIN else ("warn" if age < CRIT_MIN else "crit")
    prev = state.get("level", "ok")
    new = dict(state)
    title = ""
    last = jst(at) if at else "記録なし"
    if level == "crit" and prev != "crit":
        title = f"🚨 AI TRADER Surface停止（重大）最終連絡 {last}・{int(age)}分途絶 iPhoneから確認を"
    elif level == "warn" and prev not in ("warn", "crit"):
        title = f"⚠️ AI TRADER Surface停止の疑い 最終連絡 {last}・{int(age)}分途絶"
    elif level == "ok" and prev in ("warn", "crit"):
        title = f"✅ AI TRADER Surface復旧 生存連絡が再開 {jst(now)}"
    pending, oldest = int(hb.get("pending") or 0), parse(hb.get("oldest"))
    if level == "ok" and pending and oldest and now - oldest >= timedelta(minutes=PENDING_MIN) \
            and state.get("pending_notified") != hb.get("oldest"):
        title = title or f"⚠️ AI TRADER 未送信の重要通知{pending}件（LINE・メール送信不可）Surfaceを確認"
        new["pending_notified"] = hb.get("oldest")
    if level != prev:
        new["level"], new["since"] = level, now.isoformat(timespec="seconds")
    return level, age, title, new


def main():
    now = datetime.now(timezone.utc)
    try:
        hb = json.loads(os.environ.get("HB") or "{}")
    except ValueError:
        hb = {}
    path = "state/status.json"
    try:
        state = json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError):
        state = {"level": "ok"}
    level, age, title, new = decide(hb, state, now, os.environ.get("SIMULATE", "").strip())
    print(f"判定: {level} / 生存連絡からの経過 {age:.1f} 分 / 通知: {'あり' if title else 'なし'}")
    changed = new != state
    if changed:
        json.dump(new, open(path, "w", encoding="utf-8"), ensure_ascii=False)
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as out:
        out.write(f"title={title}\nchanged={'true' if changed else 'false'}\n")


if __name__ == "__main__":
    main()
