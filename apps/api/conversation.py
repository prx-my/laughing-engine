"""The one handoff point: every channel delivers messages here.

The brain (OpenCode, gates, Flagsmith) replaces the body of handle(). Until then it echoes,
so the channel can be tested end to end.
"""

from channels import Message, whatsapp


async def handle(msg: Message) -> None:
    send = {"whatsapp": whatsapp.send}[msg.channel]  # looked up at call time: whatsapp imports this module
    if msg.button:
        reply = f"You tapped: {msg.text} ({msg.button})"
    else:
        reply = f"Twigs got: {msg.text}" if msg.text else "I can only read text for now."
    await send(msg.user, reply, buttons=[("approve", "Approve"), ("reject", "Reject")])
