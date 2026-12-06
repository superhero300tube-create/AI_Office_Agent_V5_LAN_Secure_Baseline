"""सर्व ON/OFF सेटिंग्ज. धोकादायक सुविधा सुरुवातीला बंद."""
state = {"power": True, "remote": False, "screen": False, "mouse": False, "shell": False}


def require(name, label):
    if not state["power"]:
        raise RuntimeError("सहाय्यक OFF आहे")
    if not state[name]:
        raise RuntimeError(f"'{label}' बंद आहे. PC वरील Settings मध्ये चालू करा")
