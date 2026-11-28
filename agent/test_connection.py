import os
from openai import OpenAI


def main():
    api_key = os.getenv("DEEPSEEK_API_KEY")

    if not api_key:
        raise RuntimeError("DEEPSEEK_API_KEY is not configured")

    client = OpenAI(
        api_key=api_key,
        base_url="https://api.deepseek.com",
        timeout=30.0
    )

    response = client.chat.completions.create(
        model="deepseek-flash",
        messages=[
            {
                "role": "system",
                "content": "你是一个简洁的中文助手。"
            },
            {
                "role": "user",
                "content": "请用一句话介绍你自己。"
            }
        ],
        stream=False,
        extra_body={
            "thinking": {
                "type": "disabled"
            }
        }
    )

    print("========== DeepSeek API 调用成功 ==========")
    print("模型:", response.model)
    print("回复:", response.choices[0].message.content)

    if response.usage:
        print("Token 使用量:", response.usage.total_tokens)


if __name__ == "__main__":
    main()
