def drain(root, emit, checkpoint):
    for item in emit("orders", "pending"):
        for service in ["wallet", "reports"]:
            if not emit(service, "apply", message=item):
                return
            checkpoint(service)
        emit("orders", "ack", id=item["id"])
        checkpoint("ack")
