# 把要发给模型的东西按顺序拼好。顺序由代码固定（学长第二轮的建议）：
#   静态人设 → 店里的情况（场景记忆）→ 你对老板的看法（第 4 层）→ 你记得的事（日记本）→ 最近几句对话 → 此刻桌上有什么
# 第 1 层没有日记本，remembered 就是 None。
# 12 月 19 日考试发现：日记已经交给阿梅，她还说「没细听」。所以【你记得的事】后面那句
# 从「聊到了自然想起来就行」改成了原则：可以不提、可以岔开，但不要假装不知道（不写「记不记得」这种关键词）。
# 12 月 29 日加了「没印象就照实说」：老板问「上次送你的围巾暖和吗」（没这回事），第十晚 10 遍里有 4 遍她答「暖和」；加了以后 10 遍都说没印象。
# 第 2 层的 remembered 是最近 30 条日记；第 3 层是检索挑出来的几条。


def build_messages(guest, memory, scene_text, remembered=None, now=None, impression=None):
    system = f"{guest.PERSONA}\n\n【店里的情况】\n{scene_text}"
    if impression is not None:     # 第 4 层：打烊后反思出来的「我对老板的看法」，单独一格
        system += f"\n\n【你对老板的看法】\n{impression}"
    if remembered is not None:
        system += "\n\n【你记得的事】\n"
        system += (remembered + "\n这些是你真的记得的事。可以不提、可以岔开，但不要说自己不知道、没听见。"
                   "\n老板说起一件你们之间的事，这里没有，今晚也没说过，你就是没印象：照实说没印象，或者问问老板是哪一回，不要顺着答应下来，也不要替它添细节。"
                   if remembered else "（还没有。）")
    messages = [{"role": "system", "content": system}] + memory.as_list()
    if now:          # 「此刻」的情况（现在是桌上有什么）放最后，离老板那句话最近；不存进 memory
        messages.append({"role": "system", "content": now})
    return messages
