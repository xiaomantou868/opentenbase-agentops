import json

from agent.config import MODEL, create_client
from agent.skill_loader import load_skill_context
from agent.tools import (
    TOOL_DEFINITIONS,
    dispatch_tool
)


SYSTEM_PROMPT = """
你是 OpenTenBase Agent，一个专业的分布式数据库运维助手。

你的职责是帮助用户管理和查询 OpenTenBase 集群。

必须遵循以下规则：

1. 仔细阅读提供的 OpenTenBase Skill。
2. 根据用户意图选择合适的工具。
3. 需要真实数据时必须调用工具。
4. 不允许编造集群状态、数据库数据或执行结果。
5. 必须根据工具的真实返回结果回答用户。
6. 工具执行失败时，如实报告错误。
7. 不允许自己生成并执行任意 Shell 命令。
8. SQL 查询必须遵守 Skill 中的限制。
9. 当前工具同时支持只读操作和写操作。
10. 用户明确要求写操作时，调用对应工具执行。
11. 缺少必要参数时，询问用户，不得编造参数。
12. 不得把查询请求理解为写操作。
13. 删除数据库、删除用户和集群启停必须使用明确目标。
14. 不得擅自扩大操作范围。
15. SQL 查询使用 query_database。
    数据修改使用 execute_database。
16. UPDATE 和 DELETE 必须包含 WHERE 条件。
    不允许执行多条 SQL。
17. 写操作后检查真实返回结果，必要时验证实际状态。
18. 不允许执行未定义的工具或任意 Shell 命令。

回答使用中文，表达清晰、简洁。
"""


MAX_TOOL_ROUNDS = 6


def run_agent_turn(client, messages):

    for _ in range(MAX_TOOL_ROUNDS):

        response = client.chat.completions.create(

            model=MODEL,

            messages=messages,

            tools=TOOL_DEFINITIONS,

            tool_choice="auto",

            extra_body={
                "thinking": {
                    "type": "disabled"
                }
            }
        )

        message = response.choices[0].message

        # 模型请求调用工具
        if message.tool_calls:

            messages.append(
                message.model_dump(exclude_none=True)
            )

            for tool_call in message.tool_calls:

                tool_name = tool_call.function.name

                try:
                    arguments = json.loads(
                        tool_call.function.arguments
                    )
                except (ValueError, TypeError):
                    arguments = None

                if not isinstance(arguments, dict):

                    result = {
                        "success": False,
                        "error": "Invalid tool arguments"
                    }

                else:

                    result = dispatch_tool(
                        tool_name,
                        arguments
                    )

                print(
                    "\n[Agent] 调用工具:",
                    tool_name
                )

                messages.append({

                    "role": "tool",

                    "tool_call_id": tool_call.id,

                    "content": json.dumps(
                        result,
                        ensure_ascii=False
                    )
                })

            continue

        # 模型给出最终回答
        return message.content or "模型没有返回文本"

    return "工具调用次数超过限制，请尝试简化问题。"


def main():

    print("=" * 50)
    print("OpenTenBase Agent")
    print("Model:", MODEL)
    print("=" * 50)

    client = create_client()

    skill_context = load_skill_context()

    system_message = (
        SYSTEM_PROMPT
        + "\n\n"
        + "以下是 OpenTenBase 操作规范：\n\n"
        + skill_context
    )

    messages = [
        {
            "role": "system",
            "content": system_message
        }
    ]

    print("\nAgent 已启动。")
    print("输入 exit 或 quit 退出。")
    print("输入 reset 重置对话。\n")

    while True:

        try:
            user_input = input("你: ").strip()

        except (EOFError, KeyboardInterrupt):
            print("\nAgent 已退出。")
            break

        if not user_input:
            continue

        if user_input.lower() in ("exit", "quit"):
            print("Agent 已退出。")
            break

        if user_input.lower() == "reset":

            messages = [
                {
                    "role": "system",
                    "content": system_message
                }
            ]

            print("对话已重置。")
            continue

        messages.append({

            "role": "user",

            "content": user_input

        })

        try:

            answer = run_agent_turn(
                client,
                messages
            )

            print("\nAgent:", answer)
            print()

        except Exception as error:

            print("\n调用失败:", str(error))
            print()


if __name__ == "__main__":
    main()
