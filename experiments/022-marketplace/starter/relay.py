def drain(root, emit, checkpoint):
    for item in emit("orders", "pending"):
        emit("orders", "ack", id=item["id"])
        checkpoint("ack")
        for name in ("wallet", "reports"):
            emit(name, "apply", message=item)
            checkpoint(name)
