from urllib.parse import urlsplit

import openai
from langchain_openai import ChatOpenAI

import config


class ModelError(RuntimeError):
    pass


def make_model(key, url, model):
    if not key.strip():
        raise ModelError("请在左侧填写 API Key。")
    parsed = urlsplit(url.strip())
    if not parsed.hostname or parsed.username or parsed.query or parsed.fragment or not (
        parsed.scheme == "https" or
        (parsed.scheme == "http" and parsed.hostname in ("127.0.0.1", "localhost", "::1"))
    ):
        raise ModelError("请填写可信的 HTTPS 接口地址，本机测试可使用 HTTP。")
    if not model.strip():
        raise ModelError("请填写模型名称。")
    return ChatOpenAI(api_key=key.strip(), base_url=url.strip().rstrip("/"),
                      model=model.strip(), timeout=40, max_retries=1,
                      use_responses_api=False, streaming=False)


def request(chain, inputs):
    try:
        result = chain.invoke(inputs)
        if not result.content:
            raise ModelError("接口未返回正文，请检查模型配置。")
        return result.content
    except ModelError:
        raise
    except Exception as exc:
        config.logger.warning("model error %s", type(exc).__name__)
        if isinstance(exc, openai.APITimeoutError):
            message = "请求超时，请稍后重试。"
        elif isinstance(exc, openai.APIConnectionError):
            message = "连接失败，请检查网络与接口地址。"
        else:
            message = {
                400: "接口拒绝参数，请检查模型及兼容性。",
                401: "API Key 无效，请重新填写。",
                402: "账户余额不足，请检查计费状态。",
                403: "无访问权限，请检查密钥和模型权限。",
                404: "找不到接口或模型，请检查地址和名称。",
                429: "请求频率或额度超限，请稍后重试。",
            }.get(getattr(exc, "status_code", None), "模型请求失败，请检查接口配置和服务状态。")
        raise ModelError(message) from None
