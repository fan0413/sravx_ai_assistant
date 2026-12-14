import httpx

from app.JEV.JEV import (
    load_config,
    request_decision,
    validate_history
)

from app.JEV.JEV import RULES_VERSION

def classify_intent( message:str,history:list[dict]|None = None,):
    """判断本轮需求；调用失败时返回回退状态。"""
    try:
        if not isinstance(message,str)or not message.strip():
            raise ValueError("消息为空")

        clean_history =validate_history(
            history if history is not None else [],
        )
        config=load_config()

        with httpx.Client(
            headers={"Authorization": f"Bearer {config['api_key']}"},
            timeout=httpx.Timeout(5.0,connect=8.0),
        )as client:
            result=request_decision(
                client=client,
                endpoint=config["endpoint"],
                model=config["model"],
                message=message.strip(),
                history=clean_history,
            )
            return{
            "status":"ok",
            "probabilities": result["probabilities"],
            "rules_version": RULES_VERSION,
            "error_type":None,
            }

    except(
        httpx.HTTPError,
        ValueError,
        KeyError,
        TypeError,
    ) as error:
        return {
            "status": "fallback",
            "probabilities": None,
            "rules_version": RULES_VERSION,
            "error_type": type(error).__name__,
        }