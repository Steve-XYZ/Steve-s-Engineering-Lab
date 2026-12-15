def drain(root, emit, checkpoint):
    for item in emit("orders", "pending"):
        for name in ("wallet", "reports"):
            if emit(name, "apply", message=item) is not True:
                return
            checkpoint(name)
        if emit("orders", "ack", id=item["id"]) is not True:
            return
        checkpoint("ack")
