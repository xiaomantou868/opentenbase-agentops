import json
import subprocess
import sys

from agent.config import PROJECT_ROOT, CLI_PATH


# ==================================
# 1. 工具定义：交给 DeepSeek
# ==================================

TOOL_DEFINITIONS = [

    {
        "type": "function",
        "function": {
            "name": "get_cluster_status",
            "description": "查看 OpenTenBase 集群状态",
            "parameters": {
                "type": "object",
                "properties": {
                    "node": {
                        "type": "string",
                        "description": "可选，指定节点"
                    }
                },
                "required": []
            }
        }
    },

    {
        "type": "function",
        "function": {
            "name": "list_nodes",
            "description": "查询并筛选集群节点",
            "parameters": {
                "type": "object",
                "properties": {
                    "type": {
                        "type": "string",
                        "enum": ["cn", "dn", "gtm"]
                    },
                    "status": {
                        "type": "string",
                        "enum": ["running", "stopped", "unknown"]
                    }
                },
                "required": []
            }
        }
    },

    {
        "type": "function",
        "function": {
            "name": "list_databases",
            "description": "列出所有数据库",
            "parameters": {
                "type": "object",
                "properties": {},
                "required": []
            }
        }
    },

    {
        "type": "function",
        "function": {
            "name": "list_tables",
            "description": "列出指定数据库的数据表",
            "parameters": {
                "type": "object",
                "properties": {
                    "database": {
                        "type": "string"
                    }
                },
                "required": ["database"]
            }
        }
    },

    {
        "type": "function",
        "function": {
            "name": "query_database",
            "description": "在指定数据库执行只读 SELECT 查询",
            "parameters": {
                "type": "object",
                "properties": {
                    "database": {
                        "type": "string"
                    },
                    "sql": {
                        "type": "string",
                        "description": "单条 SELECT SQL"
                    }
                },
                "required": ["database", "sql"]
            }
        }
    },

    {
        "type": "function",
        "function": {
            "name": "list_users",
            "description": "查询数据库用户和角色",
            "parameters": {
                "type": "object",
                "properties": {},
                "required": []
            }
        }
    },

    {
        "type": "function",
        "function": {
            "name": "list_permissions",
            "description": "查询用户的数据表权限",
            "parameters": {
                "type": "object",
                "properties": {
                    "database": {
                        "type": "string"
                    },
                    "user": {
                        "type": "string"
                    },
                    "table": {
                        "type": "string"
                    }
                },
                "required": ["database", "user"]
            }
        }
    },

    {
        "type": "function",
        "function": {
            "name": "show_logs",
            "description": "查看和筛选 OpenTenBase 数据库日志",
            "parameters": {
                "type": "object",
                "properties": {
                    "file": {
                        "type": "string"
                    },
                    "lines": {
                        "type": "integer",
                        "minimum": 1,
                        "maximum": 200
                    },
                    "level": {
                        "type": "string"
                    },
                    "keyword": {
                        "type": "string"
                    }
                },
                "required": []
            }
        }
    }
]


# ==================================
# 2. CLI 执行器
# ==================================

def execute_cli(arguments, timeout=90):

    if not CLI_PATH.is_file():
        return {
            "success": False,
            "error": "CLI file not found"
        }

    command = [
        sys.executable,
        str(CLI_PATH)
    ] + arguments

    try:

        process = subprocess.run(
            command,
            cwd=str(PROJECT_ROOT),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            universal_newlines=True,
            timeout=timeout
        )

    except subprocess.TimeoutExpired:

        return {
            "success": False,
            "error": "CLI execution timed out"
        }

    except OSError as error:

        return {
            "success": False,
            "error": str(error)
        }

    output = process.stdout.strip()

    try:
        result = json.loads(output) if output else None
    except ValueError:
        result = output

    success = process.returncode == 0

    if isinstance(result, dict):
        if result.get("success") is False:
            success = False

    response = {
        "success": success,
        "exit_code": process.returncode,
        "data": result
    }

    if process.stderr.strip():
        response["stderr"] = process.stderr.strip()

    return response


# ==================================
# 3. 工具参数验证
# ==================================

ALLOWED_ARGUMENTS = {

    "get_cluster_status": {"node"},

    "list_nodes": {"type", "status"},

    "list_databases": set(),

    "list_tables": {"database"},

    "query_database": {"database", "sql"},

    "list_users": set(),

    "list_permissions": {
        "database", "user", "table"
    },

    "show_logs": {
        "file", "lines", "level", "keyword"
    }
}


def required_string(args, key):

    value = args.get(key)

    if not isinstance(value, str) or not value.strip():
        raise ValueError(
            "Missing or invalid argument: " + key
        )

    return value.strip()


# ==================================
# 4. 工具执行分发
# ==================================

def dispatch_tool(name, arguments):

    if not isinstance(arguments, dict):
        return {
            "success": False,
            "error": "Tool arguments must be an object"
        }

    if name not in ALLOWED_ARGUMENTS:
        return {
            "success": False,
            "error": "Unknown tool: " + name
        }

    extra = set(arguments) - ALLOWED_ARGUMENTS[name]

    if extra:
        return {
            "success": False,
            "error": "Unexpected arguments: " + str(sorted(extra))
        }

    args = arguments

    try:

        if name == "get_cluster_status":

            command = ["cluster", "status"]

            if args.get("node"):
                command.extend([
                    "--node",
                    required_string(args, "node")
                ])

        elif name == "list_nodes":

            command = ["nodes"]

            if args.get("type"):
                if args["type"] not in ("cn", "dn", "gtm"):
                    raise ValueError("Invalid node type")

                command.extend(["--type", args["type"]])

            if args.get("status"):
                if args["status"] not in (
                    "running", "stopped", "unknown"
                ):
                    raise ValueError("Invalid node status")

                command.extend(["--status", args["status"]])

        elif name == "list_databases":

            command = ["db", "list"]

        elif name == "list_tables":

            command = [
                "table", "list",
                "--database",
                required_string(args, "database")
            ]

        elif name == "query_database":

            command = [
                "db", "query",
                "--database",
                required_string(args, "database"),
                "--sql",
                required_string(args, "sql")
            ]

        elif name == "list_users":

            command = ["user", "list"]

        elif name == "list_permissions":

            command = [
                "permission", "list",
                "--database",
                required_string(args, "database"),
                "--user",
                required_string(args, "user")
            ]

            if args.get("table"):
                command.extend([
                    "--table",
                    required_string(args, "table")
                ])

        elif name == "show_logs":

            command = ["logs", "show"]

            if args.get("file"):
                command.extend([
                    "--file",
                    required_string(args, "file")
                ])

            if "lines" in args:
                lines = args["lines"]

                if (
                    isinstance(lines, bool)
                    or not isinstance(lines, int)
                    or not 1 <= lines <= 200
                ):
                    raise ValueError(
                        "lines must be between 1 and 200"
                    )

                command.extend([
                    "--lines", str(lines)
                ])

            if args.get("level"):
                command.extend([
                    "--level",
                    required_string(args, "level")
                ])

            if args.get("keyword"):
                command.extend([
                    "--keyword",
                    required_string(args, "keyword")
                ])

        else:

            raise ValueError("Unsupported tool")

        return execute_cli(command)

    except (ValueError, KeyError) as error:

        return {
            "success": False,
            "error": str(error)
        }


# ==================================
# 5. 写操作工具扩展
# ==================================

def write_tool(name, description, properties, required):
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": properties,
                "required": required,
                "additionalProperties": False
            }
        }
    }


WRITE_TOOL_DEFINITIONS = [

    write_tool(
        "create_database",
        "创建一个新的 OpenTenBase 数据库",
        {
            "name": {"type": "string", "description": "数据库名称"}
        },
        ["name"]
    ),

    write_tool(
        "create_table",
        "在指定数据库中创建数据表，只允许 CREATE TABLE 语句",
        {
            "database": {"type": "string"},
            "sql": {"type": "string"}
        },
        ["database", "sql"]
    ),

    write_tool(
        "execute_database",
        "执行单条 INSERT、UPDATE 或 DELETE SQL。UPDATE 和 DELETE 必须包含 WHERE 条件，不支持 DDL 和多条 SQL",
        {
            "database": {"type": "string"},
            "sql": {"type": "string"}
        },
        ["database", "sql"]
    ),

    write_tool(
        "create_user",
        "创建一个新的数据库登录用户",
        {
            "name": {"type": "string"}
        },
        ["name"]
    ),

    write_tool(
        "drop_user",
        "删除指定数据库用户",
        {
            "name": {"type": "string"}
        },
        ["name"]
    ),

    write_tool(
        "grant_permission",
        "授予用户指定数据表权限",
        {
            "database": {"type": "string"},
            "table": {"type": "string"},
            "user": {"type": "string"},
            "privilege": {
                "type": "string",
                "enum": ["SELECT", "INSERT", "UPDATE", "DELETE"]
            }
        },
        ["database", "table", "user", "privilege"]
    ),

    write_tool(
        "revoke_permission",
        "撤销用户指定数据表权限",
        {
            "database": {"type": "string"},
            "table": {"type": "string"},
            "user": {"type": "string"},
            "privilege": {
                "type": "string",
                "enum": ["SELECT", "INSERT", "UPDATE", "DELETE"]
            }
        },
        ["database", "table", "user", "privilege"]
    ),

    write_tool(
        "drop_database",
        "删除指定数据库",
        {
            "name": {"type": "string"}
        },
        ["name"]
    ),

    write_tool(
        "start_cluster",
        "启动整个集群或指定节点。target 使用 all 或节点地址",
        {
            "target": {"type": "string"}
        },
        ["target"]
    ),

    write_tool(
        "stop_cluster",
        "停止整个集群或指定节点。target 使用 all 或节点地址",
        {
            "target": {"type": "string"}
        },
        ["target"]
    )
]


# 将新工具加入 DeepSeek 工具列表
TOOL_DEFINITIONS.extend(WRITE_TOOL_DEFINITIONS)


WRITE_ALLOWED_ARGUMENTS = {
    "create_database": {"name"},
    "create_table": {"database", "sql"},
    "execute_database": {"database", "sql"},
    "create_user": {"name"},
    "drop_user": {"name"},
    "grant_permission": {
        "database", "table", "user", "privilege"
    },
    "revoke_permission": {
        "database", "table", "user", "privilege"
    },
    "drop_database": {"name"},
    "start_cluster": {"target"},
    "stop_cluster": {"target"}
}


# 保存原有只读工具分发函数
READ_ONLY_DISPATCH = dispatch_tool


def dispatch_write_tool(name, arguments):

    if not isinstance(arguments, dict):
        return {
            "success": False,
            "error": "Tool arguments must be an object"
        }

    extra = set(arguments) - WRITE_ALLOWED_ARGUMENTS[name]

    if extra:
        return {
            "success": False,
            "error": "Unexpected arguments: " + str(sorted(extra))
        }

    try:

        if name == "create_database":

            db = required_string(arguments, "name")

            command = ["db", "create", db]

        elif name == "create_table":

            command = [
                "table", "create",
                "--database",
                required_string(arguments, "database"),
                "--sql",
                required_string(arguments, "sql")
            ]

        elif name == "execute_database":

            command = [
                "db", "execute",
                "--database",
                required_string(arguments, "database"),
                "--sql",
                required_string(arguments, "sql")
            ]

        elif name == "create_user":

            command = [
                "user", "create",
                required_string(arguments, "name")
            ]

        elif name == "drop_user":

            username = re

            command = [
                "user", "drop",
                username,
                "--confirm", username
            ]

        elif name == "grant_permission":

            command = [
                "permission", "grant",
                "--database",
                required_string(arguments, "database"),
                "--table",
                required_string(arguments, "table"),
                "--user",
                required_string(arguments, "user"),
                "--privilege",
                required_string(arguments, "privilege")
            ]

        elif name == "revoke_permission":

            command = [
                "permission", "revoke",
                "--database",
                required_string(arguments, "database"),
                "--table",
                required_string(arguments, "table"),
                "--user",
                required_string(arguments, "user"),
                "--privilege",
                required_string(arguments, "privilege")
            ]

        elif name == "drop_database":

            db = required_string(arguments, "name")

            command = [
                "db", "drop",
                db,
                "--confirm", db
            ]

        elif name in ("start_cluster", "stop_cluster"):

            action = (
                "start" if name == "start_cluster"
                else "stop"
            )

            target = required_string(arguments, "target")

            if target.lower() == "all":

                # 获取真实集群名称，构造 CLI 所需确认短语
                status = execute_cli(["cluster", "status"])

                if (
                    not status.get("success")
                    or not isinstance(status.get("data"), dict)
                ):
                    raise RuntimeError(
                        "Cannot retrieve cluster status"
                    )

                cluster_name = status["data"].get("cluster")

                if not cluster_name:
                    raise RuntimeError(
                        "Cannot determine cluster name"
                    )

                command = [
                    "cluster", action,
                    "--all",
                    "--confirm",
                    "{} {}".format(
                        action.upper(), cluster_name
                    )
                ]

            else:

                command = [
                    "cluster", action,
                    "--node", target,
                    "--confirm",
                    "{} {}".format(
                        action.upper(), target
                    )
                ]

        else:
            raise ValueError("Unsupported write tool")

        timeout = 180 if name in (
            "start_cluster", "stop_cluster"
        ) else 90

        return execute_cli(command, timeout=timeout)

    except (ValueError, KeyError, TypeError, RuntimeError) as error:

        return {
            "success": False,
            "error": str(error)
        }


# 统一工具入口：保留原有只读分发，增加写操作
def dispatch_tool(name, arguments):

    if name in WRITE_ALLOWED_ARGUMENTS:
        return dispatch_write_tool(name, arguments)

    return READ_ONLY_DISPATCH(name, arguments)

