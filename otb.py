
#!/usr/bin/env python
# -*- coding: utf-8 -*-

import argparse
import csv
import glob
import json
import os
import re
import shutil
import subprocess
import sys

CTL_DIR = "/data/opentenbase/opentenbase_ctl"
BIN_DIR = "/data/opentenbase/install/opentenbase/5.21.8/bin"
LIB_DIR = "/data/opentenbase/install/opentenbase/5.21.8/lib"
LOG_DIR = "/data/opentenbase/run/instance/opentenbase01/cn0001/data/pg_log"


def build_env():
    env = os.environ.copy()

    env["PATH"] = os.pathsep.join([
        CTL_DIR,
        BIN_DIR,
        env.get("PATH", "")
    ])

    env["LD_LIBRARY_PATH"] = os.pathsep.join([
        LIB_DIR,
        env.get("LD_LIBRARY_PATH", "")
    ])

    return env


def parse_status(output):
    result = {
        "cluster": None,
        "version": None,
        "nodes": [],
        "summary": {}
    }

    match = re.search(
        r"Instance name:\s*(\S+)", output
    )
    if match:
        result["cluster"] = match.group(1)

    match = re.search(
        r"Version:\s*(\S+)", output
    )
    if match:
        result["version"] = match.group(1)

    pattern = re.compile(
        r"^\s*Node\s+(\S+)\(([^)]+)\)\s+is\s+(\S+)"
    )

    for line in output.splitlines():
        match = pattern.search(line)

        if not match:
            continue

        name, endpoint, status = match.groups()

        host, _, port = endpoint.rpartition(":")

        result["nodes"].append({
            "name": name,
            "host": host,
            "port": int(port) if port.isdigit() else port,
            "status": status
        })

    summary_pattern = re.compile(
        r"\[Result\]\s*Total:\s*(\d+),"
        r"\s*Running:\s*(\d+),"
        r"\s*Stopped:\s*(\d+),"
        r"\s*Unknown:\s*(\d+)"
    )

    match = summary_pattern.search(output)

    if match:
        total, running, stopped, unknown = map(
            int, match.groups()
        )
    else:
        nodes = result["nodes"]
        total = len(nodes)
        running = sum(
            n["status"].lower() == "running"
            for n in nodes
        )
        stopped = sum(
            n["status"].lower() == "stopped"
            for n in nodes
        )
        unknown = total - running - stopped

    result["summary"] = {
        "total": total,
        "running": running,
        "stopped": stopped,
        "unknown": unknown
    }

    if total == 0:
        result["health"] = "unknown"
    elif running == total:
        result["health"] = "healthy"
    else:
        result["health"] = "degraded"

    return result


def get_status(node=None):
    env = build_env()

    ctl = shutil.which(
        "opentenbase_ctl",
        path=env["PATH"]
    )

    if not ctl:
        raise RuntimeError(
            "Cannot find opentenbase_ctl"
        )

    command = [ctl, "status"]

    if node:
        command.extend(["--node", node])

    process = subprocess.run(
        command,
        cwd=CTL_DIR,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        universal_newlines=True,
        timeout=30
    )

    if process.returncode != 0:
        raise RuntimeError(
            process.stderr or process.stdout
        )

    result = parse_status(process.stdout)

    # Check whether parsed node count matches native summary
    result["data_consistent"] = (
        len(result["nodes"]) == result["summary"]["total"]
    )

    if not result["data_consistent"]:
        result["health"] = "unknown"
        result["warning"] = (
            "Parsed node count does not match cluster summary"
        )

    result["success"] = True

    return result


def get_nodes(node_type=None, node_status=None):
    """Query and filter cluster nodes."""

    result = get_status()

    if not result.get("success"):
        return result

    # Prevent returning incomplete node information
    if not result.get("data_consistent", False):
        return {
            "success": False,
            "error": "Cluster node data is inconsistent"
        }

    nodes = result["nodes"]

    # Filter by node type
    if node_type:
        nodes = [
            node for node in nodes
            if node["name"].lower().startswith(node_type)
        ]

    # Filter by node status
    if node_status:
        nodes = [
            node for node in nodes
            if node["status"].lower() == node_status
        ]

    # Add node type information
    for node in nodes:
        name = node["name"].lower()

        if name.startswith("gtm"):
            node["type"] = "GTM"
        elif name.startswith("cn"):
            node["type"] = "CN"
        elif name.startswith("dn"):
            node["type"] = "DN"
        else:
            node["type"] = "UNKNOWN"

    # Return only requested node information
    return nodes



def run_sql(sql, database="postgres", node="cn-master"):
    """Execute SQL through native OpenTenBase CLI."""

    env = build_env()

    ctl = shutil.which(
        "opentenbase_ctl",
        path=env["PATH"]
    )

    if not ctl:
        raise RuntimeError("Cannot find opentenbase_ctl")

    command = [
        ctl,
        "sql",
        "--node", node,
        "--user", "opentenbase",
        "--db", database,
        "--sql", sql
    ]

    process = subprocess.run(
        command,
        cwd=CTL_DIR,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        universal_newlines=True,
        timeout=60
    )

    if process.returncode != 0:
        raise RuntimeError(
            process.stderr or process.stdout
        )

    success_match = re.search(
        r"Success:\s*(\d+)",
        process.stdout
    )

    if success_match and int(success_match.group(1)) == 0:
        raise RuntimeError(process.stdout)

    return process.stdout


def get_database_list():
    """Return database names."""

    sql = (
        "SELECT datname "
        "FROM pg_database "
        "ORDER BY datname;"
    )

    output = run_sql(sql)

    match = re.search(
        r"Result:\s*(.*?)"
        r"\(\s*\d+\s+rows?\s*\)",
        output,
        re.IGNORECASE | re.DOTALL
    )

    if not match:
        raise RuntimeError(
            "Cannot parse database query result"
        )

    lines = [
        line.strip()
        for line in match.group(1).splitlines()
        if line.strip()
    ]

    separator_index = None

    for i, line in enumerate(lines):
        if re.fullmatch(r"[-+]+", line):
            separator_index = i
            break

    if separator_index is None:
        raise RuntimeError(
            "Cannot find SQL result separator"
        )

    databases = []

    for line in lines[separator_index + 1:]:
        if re.fullmatch(r"[-+]+", line):
            continue

        databases.append({
            "name": line
        })

    return databases




def create_database(name):
    """Create a database and verify the result."""

    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,62}", name):
        raise ValueError("Invalid database name")

    databases = get_database_list()

    if any(item["name"] == name for item in databases):
        raise ValueError("Database already exists: " + name)

    sql = 'CREATE DATABASE "{}";'.format(name)

    run_sql(sql)

    databases = get_database_list()

    if not any(item["name"] == name for item in databases):
        raise RuntimeError("Database creation verification failed")

    return {
        "success": True,
        "database": name,
        "message": "Database created successfully"
    }



def get_table_list(database):
    """List user tables in a database."""

    sql = (
        "SELECT schemaname, tablename "
        "FROM pg_tables "
        "WHERE schemaname NOT IN "
        "('pg_catalog', 'information_schema') "
        "ORDER BY schemaname, tablename;"
    )

    output = run_sql(sql, database=database)

    match = re.search(
        r"Result:\s*(.*?)"
        r"\(\s*\d+\s+rows?\s*\)",
        output,
        re.IGNORECASE | re.DOTALL
    )

    if not match:
        raise RuntimeError(
            "Cannot parse table query result"
        )

    rows = []

    for line in match.group(1).splitlines():

        if "|" not in line:
            continue

        parts = [
            item.strip()
            for item in line.split("|")
        ]

        if len(parts) < 2:
            continue

        if parts[0].lower() == "schemaname":
            continue

        if not parts[0] or not parts[1]:
            continue

        if re.fullmatch(r"[-+\s]+", line):
            continue

        rows.append({
            "schema": parts[0],
            "name": parts[1]
        })

    return rows



def parse_query_result(output):
    """Parse OpenTenBase SQL table output into dictionaries."""

    marker = re.search(
        r"Result:[ \t]*\r?\n",
        output
    )

    if not marker:
        raise RuntimeError("Cannot find SQL result")

    body = output[marker.end():]

    total_match = re.search(
        r"\nTotal:\s*\d+",
        body
    )

    if total_match:
        body = body[:total_match.start()]

    lines = body.splitlines()

    separator_pattern = re.compile(
        r"\s*:?-{2,}:?(?:\s*\+\s*:?-{2,}:?)*\s*"
    )

    separator_index = None

    for i, line in enumerate(lines):
        if separator_pattern.fullmatch(line):
            separator_index = i
            break

    if separator_index is None:
        raise RuntimeError("Cannot find SQL table separator")

    # Get column names
    header_index = separator_index - 1

    while header_index >= 0 and not lines[header_index].strip():
        header_index -= 1

    if header_index < 0:
        raise RuntimeError("Cannot find SQL column names")

    headers = [
        item.strip()
        for item in lines[header_index].split("|")
    ]

    if not headers or any(not item for item in headers):
        raise RuntimeError("Invalid SQL column names")

    rows = []

    # Parse data rows
    for line in lines[separator_index + 1:]:

        stripped = line.strip()

        if not stripped:
            continue

        if re.fullmatch(
            r"\(\s*\d+\s+rows?\s*\)",
            stripped,
            re.IGNORECASE
        ):
            break

        if len(headers) > 1:
            if "|" not in line:
                continue

            values = [
                item.strip()
                for item in line.split("|")
            ]
        else:
            values = [stripped]

        if len(values) != len(headers):
            raise RuntimeError(
                "SQL row format does not match column count"
            )

        rows.append(dict(zip(headers, values)))

    return rows


def query_database(database, sql):
    """Execute a single read-only SELECT statement."""

    if not sql or not sql.strip():
        raise ValueError("SQL cannot be empty")

    statement = sql.strip()

    # Remove optional trailing semicolon
    if statement.endswith(";"):
        statement = statement[:-1].rstrip()

    # Reject multiple SQL statements
    if ";" in statement:
        raise ValueError("Only one SQL statement is allowed")

    # Only allow SELECT in this command
    if not re.match(r"(?i)^SELECT\b", statement):
        raise ValueError(
            "Only SELECT statements are allowed. "
            "Use a separate command for data modification."
        )

    output = run_sql(
        statement,
        database=database
    )

    return parse_query_result(output)


def execute_database(database, sql):
    """Execute INSERT, UPDATE or DELETE statements."""

    statement = sql.strip()

    if not statement:
        raise ValueError("SQL cannot be empty")

    # Remove strings and comments before validation
    clean = re.sub(
        r"""'(?:''|[^'])*'|"(?:\"\"|[^"])*"|--[^\r\n]*|/\*.*?\*/""",
        " ",
        statement,
        flags=re.S
    ).strip()

    # Remove one optional trailing semicolon
    if clean.endswith(";"):
        clean = clean[:-1].rstrip()

    # Reject multiple statements
    if ";" in clean:
        raise ValueError("Multiple SQL statements are not allowed")

    # Only allow INSERT, UPDATE and DELETE
    match = re.match(
        r"(?i)^(INSERT|UPDATE|DELETE)\b",
        clean
    )

    if not match:
        raise ValueError(
            "Only INSERT, UPDATE and DELETE are allowed"
        )

    operation = match.group(1).upper()

    # Require WHERE for UPDATE and DELETE
    if operation in ("UPDATE", "DELETE"):
        if not re.search(r"\bWHERE\b", clean, re.I):
            raise ValueError(
                "{} requires a WHERE condition".format(operation)
            )

    output = run_sql(
        statement,
        database=database
    )

    # Check native SQL execution result
    success_match = re.search(
        r"Success:\s*(\d+)",
        output
    )

    if not success_match or int(success_match.group(1)) < 1:
        raise RuntimeError("SQL execution failed")

    # Parse affected rows
    if operation == "INSERT":
        affected_match = re.search(
            r"\bINSERT\s+\d+\s+(\d+)\b",
            output
        )
    else:
        affected_match = re.search(
            r"\b{}\s+(\d+)\b".format(operation),
            output
        )

    if not affected_match:
        raise RuntimeError(
            "Cannot parse affected rows"
        )

    return {
        "success": True,
        "operation": operation,
        "affected_rows": int(affected_match.group(1))
    }




def drop_database(name, confirm_name):
    """Drop a database with explicit name confirmation."""

    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,62}", name):
        raise ValueError("Invalid database name")

    if confirm_name != name:
        raise ValueError("Database name confirmation does not match")

    protected = {
        "postgres",
        "template0",
        "template1",
        "template0_ora",
        "template1_ora"
    }

    if name.lower() in protected:
        raise ValueError("Cannot drop a protected system database")

    databases = get_database_list()

    if not any(item["name"] == name for item in databases):
        raise ValueError("Database does not exist: " + name)

    sql = 'DROP DATABASE "{}";'.format(name)

    run_sql(sql, database="postgres")

    databases = get_database_list()

    if any(item["name"] == name for item in databases):
        raise RuntimeError("Database deletion verification failed")

    return {
        "success": True,
        "database": name,
        "message": "Database dropped successfully"
    }


def manage_cluster(action, node=None, confirm=None):
    """Start or stop the entire cluster or a specified node."""

    if action not in ("start", "stop"):
        raise ValueError("Unsupported cluster action")

    if node is not None:
        node = node.strip()
        if not node:
            raise ValueError("Node cannot be empty")

    target = node if node else "opentenbase01"

    expected = "{} {}".format(
        action.upper(),
        target
    )

    if confirm != expected:
        raise ValueError(
            "Confirmation mismatch. Expected: " + expected
        )

    env = build_env()

    ctl = shutil.which(
        "opentenbase_ctl",
        path=env["PATH"]
    )

    if not ctl:
        raise RuntimeError("Cannot find opentenbase_ctl")

    command = [ctl, action]

    if node:
        command.extend(["--node", node])

    process = subprocess.run(
        command,
        cwd=CTL_DIR,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        universal_newlines=True,
        timeout=300
    )

    return {
        "success": process.returncode == 0,
        "action": action,
        "target": target,
        "returncode": process.returncode,
        "stdout": process.stdout.strip(),
        "stderr": process.stderr.strip()
    }



def create_table(database, sql):
    """Create a user table and verify its existence."""

    if not re.fullmatch(
        r"[A-Za-z_][A-Za-z0-9_]{0,62}",
        database
    ):
        raise ValueError("Invalid database name")

    if not sql or not sql.strip():
        raise ValueError("SQL cannot be empty")

    statement = sql.strip()

    validation_sql = statement.rstrip(";").rstrip()

    if ";" in validation_sql:
        raise ValueError("Only one SQL statement is allowed")

    match = re.match(
        r"(?is)^CREATE\s+TABLE\s+"
        r"(?:IF\s+NOT\s+EXISTS\s+)?"
        r"([A-Za-z_][A-Za-z0-9_]*)\s*\(",
        validation_sql
    )

    if not match:
        raise ValueError(
            "Only CREATE TABLE statements are allowed. "
            "Use an unqualified table name."
        )

    table_name = match.group(1)

    run_sql(
        statement,
        database=database
    )

    tables = get_table_list(database)

    if not any(
        item["name"] == table_name
        for item in tables
    ):
        raise RuntimeError(
            "Table creation verification failed"
        )

    return {
        "success": True,
        "database": database,
        "table": table_name,
        "message": "Table created successfully"
    }


def validate_identifier(value, label):
    """Validate a simple SQL identifier."""

    if not isinstance(value, str) or not re.fullmatch(
        r"[A-Za-z_][A-Za-z0-9_]{0,62}",
        value
    ):
        raise ValueError("Invalid {}: {}".format(label, value))

    return value


def get_user_list():
    """List database roles and login users."""

    sql = (
        "SELECT rolname, rolsuper, rolcreatedb, "
        "rolcreaterole, rolcanlogin "
        "FROM pg_roles ORDER BY rolname;"
    )

    return query_database("postgres", sql)


def get_user_info(name):
    """Get one role's information."""

    validate_identifier(name, "username")

    sql = (
        "SELECT rolname, rolsuper, rolcreatedb, "
        "rolcreaterole, rolcanlogin "
        "FROM pg_roles WHERE rolname = '{}';"
    ).format(name)

    rows = query_database("postgres", sql)

    return rows[0] if rows else None


def create_user(name):
    """Create a login role."""

    validate_identifier(name, "username")

    if get_user_info(name):
        raise ValueError("User already exists: " + name)

    sql = 'CREATE ROLE "{}" LOGIN;'.format(name)

    run_sql(sql, database="postgres")

    if not get_user_info(name):
        raise RuntimeError("User creation verification failed")

    return {
        "success": True,
        "user": name,
        "message": "User created successfully"
    }


def drop_user(name, confirm_name):
    """Drop a role with explicit confirmation."""

    validate_identifier(name, "username")

    if confirm_name != name:
        raise ValueError("Username confirmation does not match")

    role = get_user_info(name)

    if not role:
        raise ValueError("User does not exist: " + name)

    if (
        name.lower() == "opentenbase"
        or name.lower().startswith("pg_")
        or role["rolsuper"].lower() == "t"
    ):
        raise ValueError("Cannot drop a protected system or superuser role")

    sql = 'DROP ROLE "{}";'.format(name)

    run_sql(sql, database="postgres")

    if get_user_info(name):
        raise RuntimeError("User deletion verification failed")

    return {
        "success": True,
        "user": name,
        "message": "User dropped successfully"
    }


def validate_permission_target(database, table, user):
    """Validate database, table and user before permission changes."""

    validate_identifier(database, "database")
    validate_identifier(table, "table")
    validate_identifier(user, "username")

    databases = get_database_list()

    if not any(item["name"] == database for item in databases):
        raise ValueError("Database does not exist: " + database)

    if not get_user_info(user):
        raise ValueError("User does not exist: " + user)

    tables = get_table_list(database)

    if not any(
        item["schema"] == "public" and item["name"] == table
        for item in tables
    ):
        raise ValueError(
            "Table does not exist in public schema: " + table
        )


def get_permission_list(database, user, table=None):
    """List direct table privileges granted to a user."""

    validate_identifier(database, "database")
    validate_identifier(user, "username")

    databases = get_database_list()

    if not any(item["name"] == database for item in databases):
        raise ValueError("Database does not exist: " + database)

    if not get_user_info(user):
        raise ValueError("User does not exist: " + user)

    sql = (
        "SELECT grantee, table_schema, table_name, privilege_type "
        "FROM information_schema.role_table_grants "
        "WHERE grantee = '{}' AND table_schema = 'public'"
    ).format(user)

    if table:
        validate_identifier(table, "table")
        sql += " AND table_name = '{}'".format(table)

    sql += " ORDER BY table_name, privilege_type;"

    return query_database(database, sql)


def grant_permission(database, table, user, privilege):
    """Grant a whitelisted table privilege."""

    allowed = ["SELECT", "INSERT", "UPDATE", "DELETE"]

    privilege = privilege.upper()

    if privilege not in allowed:
        raise ValueError("Unsupported privilege: " + privilege)

    validate_permission_target(database, table, user)

    sql = (
        'GRANT {} ON TABLE public."{}" TO "{}";'
    ).format(privilege, table, user)

    run_sql(sql, database=database)

    permissions = get_permission_list(
        database, user, table
    )

    if not any(
        item["privilege_type"] == privilege
        for item in permissions
    ):
        raise RuntimeError("Permission grant verification failed")

    return {
        "success": True,
        "database": database,
        "table": table,
        "user": user,
        "privilege": privilege,
        "message": "Permission granted successfully"
    }


def revoke_permission(database, table, user, privilege):
    """Revoke a whitelisted table privilege."""

    allowed = ["SELECT", "INSERT", "UPDATE", "DELETE"]

    privilege = privilege.upper()

    if privilege not in allowed:
        raise ValueError("Unsupported privilege: " + privilege)

    validate_permission_target(database, table, user)

    before = get_permission_list(
        database, user, table
    )

    existed = any(
        item["privilege_type"] == privilege
        for item in before
    )

    sql = (
        'REVOKE {} ON TABLE public."{}" FROM "{}";'
    ).format(privilege, table, user)

    run_sql(sql, database=database)

    after = get_permission_list(
        database, user, table
    )

    if any(
        item["privilege_type"] == privilege
        for item in after
    ):
        raise RuntimeError("Permission revoke verification failed")

    return {
        "success": True,
        "database": database,
        "table": table,
        "user": user,
        "privilege": privilege,
        "revoked": existed,
        "message": "Permission revoked successfully"
    }



def show_logs(log_file=None, lines=20, level=None, keyword=None):
    """Read and filter OpenTenBase CSV logs."""

    if lines < 1 or lines > 10000:
        raise ValueError("Lines must be between 1 and 10000")

    # Find the latest CSV log file automatically
    if log_file:
        log_file = os.path.abspath(
            os.path.expanduser(log_file)
        )
    else:
        candidates = glob.glob(
            os.path.join(LOG_DIR, "postgresql-*.csv")
        )

        if not candidates:
            raise RuntimeError(
                "No CSV log files found: " + LOG_DIR
            )

        log_file = max(
            candidates,
            key=os.path.getmtime
        )

    if not os.path.isfile(log_file):
        raise FileNotFoundError(
            "Log file does not exist: " + log_file
        )

    total_records = 0
    invalid_records = 0
    matched_records = []

    # Read CSV safely
    with open(
        log_file,
        "r",
        encoding="utf-8",
        errors="replace",
        newline=""
    ) as file:

        reader = csv.reader(file)

        for row in reader:

            if not row:
                continue

            total_records += 1

            # Confirmed CSV fields require at least 18 columns
            if len(row) < 18:
                invalid_records += 1
                continue

            record = {
                "timestamp": row[0],
                "user": row[2] or None,
                "database": row[3] or None,
                "level": row[15],
                "sqlstate": row[16],
                "message": row[17]
            }

            # Filter by log level
            if level:
                if record["level"].upper() != level.upper():
                    continue

            # Filter by keyword
            if keyword:
                if keyword.casefold() not in record["message"].casefold():
                    continue

            matched_records.append(record)

    # Return the most recent N matching records
    selected = matched_records[-lines:]

    return {
        "success": True,
        "log_file": log_file,
        "total_records": total_records,
        "matched_records": len(matched_records),
        "returned": len(selected),
        "invalid_records": invalid_records,
        "filters": {
            "level": level,
            "keyword": keyword
        },
        "records": selected
    }



def main():
    parser = argparse.ArgumentParser(
        description="OpenTenBase Agent CLI"
    )

    subparsers = parser.add_subparsers(
        dest="command",
        required=True
    )

    cluster_parser = subparsers.add_parser(
        "cluster",
        help="Cluster management"
    )

    cluster_subparsers = cluster_parser.add_subparsers(
        dest="cluster_command",
        required=True
    )

    cluster_status_parser = cluster_subparsers.add_parser(
        "status",
        help="Show cluster status"
    )

    cluster_status_parser.add_argument(
        "--node",
        help="Specify a node"
    )

    for action in ("start", "stop"):

        action_parser = cluster_subparsers.add_parser(
            action,
            help="Start or stop cluster"
        )

        target_group = action_parser.add_mutually_exclusive_group(
            required=True
        )

        target_group.add_argument(
            "--all",
            action="store_true",
            help="Target the entire cluster"
        )

        target_group.add_argument(
            "--node",
            help="Target a specified node or node group"
        )

        action_parser.add_argument(
            "--confirm",
            required=True,
            help="Confirmation phrase"
        )

    status_parser = subparsers.add_parser(
        "status",
        help="Show cluster status"
    )

    status_parser.add_argument(
        "--node",
        help="Specify a node"
    )

    status_parser.add_argument(
        "--raw",
        action="store_true",
        help="Show original output"
    )

    nodes_parser = subparsers.add_parser(
        "nodes",
        help="List and filter cluster nodes"
    )

    nodes_parser.add_argument(
        "--type",
        choices=["cn", "dn", "gtm"],
        help="Filter by node type"
    )

    nodes_parser.add_argument(
        "--status",
        choices=["running", "stopped", "unknown"],
        help="Filter by node status"
    )

    table_parser = subparsers.add_parser(
        "table",
        help="Table management"
    )

    table_subparsers = table_parser.add_subparsers(
        dest="table_command",
        required=True
    )

    table_list_parser = table_subparsers.add_parser(
        "list",
        help="List database tables"
    )

    table_list_parser.add_argument(
        "--database",
        required=True,
        help="Database name"
    )

    table_create_parser = table_subparsers.add_parser(
        "create",
        help="Create database table"
    )

    table_create_parser.add_argument(
        "--database",
        required=True,
        help="Database name"
    )

    table_create_parser.add_argument(
        "--sql",
        required=True,
        help="CREATE TABLE statement"
    )

    user_parser = subparsers.add_parser(
        "user",
        help="User and role management"
    )

    user_subparsers = user_parser.add_subparsers(
        dest="user_command",
        required=True
    )

    user_subparsers.add_parser(
        "list",
        help="List users and roles"
    )

    user_create_parser = user_subparsers.add_parser(
        "create",
        help="Create login user"
    )

    user_create_parser.add_argument(
        "name",
        help="Username"
    )

    user_drop_parser = user_subparsers.add_parser(
        "drop",
        help="Drop a user"
    )

    user_drop_parser.add_argument(
        "name",
        help="Username"
    )

    user_drop_parser.add_argument(
        "--confirm",
        required=True,
        help="Type username to confirm deletion"
    )

    permission_parser = subparsers.add_parser(
        "permission",
        help="Table permission management"
    )

    permission_subparsers = permission_parser.add_subparsers(
        dest="permission_command",
        required=True
    )

    permission_list_parser = permission_subparsers.add_parser(
        "list",
        help="List user table permissions"
    )

    permission_list_parser.add_argument(
        "--database",
        required=True
    )

    permission_list_parser.add_argument(
        "--user",
        required=True
    )

    permission_list_parser.add_argument(
        "--table"
    )

    for action in ("grant", "revoke"):

        permission_action_parser = permission_subparsers.add_parser(
            action,
            help="Grant or revoke table permission"
        )

        permission_action_parser.add_argument(
            "--database",
            required=True
        )

        permission_action_parser.add_argument(
            "--table",
            required=True
        )

        permission_action_parser.add_argument(
            "--user",
            required=True
        )

        permission_action_parser.add_argument(
            "--privilege",
            required=True,
            choices=["SELECT", "INSERT", "UPDATE", "DELETE"]
        )

    logs_parser = subparsers.add_parser(
        "logs",
        help="Database log management"
    )

    logs_subparsers = logs_parser.add_subparsers(
        dest="logs_command",
        required=True
    )

    logs_show_parser = logs_subparsers.add_parser(
        "show",
        help="Show and filter database logs"
    )

    logs_show_parser.add_argument(
        "--file",
        help="Specify CSV log file"
    )

    logs_show_parser.add_argument(
        "--lines",
        type=int,
        default=20,
        help="Number of recent records (default: 20)"
    )

    logs_show_parser.add_argument(
        "--level",
        help="Filter by log level, e.g. WARNING or ERROR"
    )

    logs_show_parser.add_argument(
        "--keyword",
        help="Search keyword in log message"
    )

    db_parser = subparsers.add_parser(
        "db",
        help="Database management"
    )

    db_subparsers = db_parser.add_subparsers(
        dest="db_command",
        required=True
    )

    db_subparsers.add_parser(
        "list",
        help="List databases"
    )

    create_parser = db_subparsers.add_parser(
        "create",
        help="Create database"
    )

    create_parser.add_argument(
        "name",
        help="New database name"
    )

    tables_parser = db_subparsers.add_parser(
        "tables",
        help="List database tables"
    )

    tables_parser.add_argument(
        "--database",
        required=True,
        help="Database name"
    )

    query_parser = db_subparsers.add_parser(
        "query",
        help="Execute SQL SELECT query"
    )

    query_parser.add_argument(
        "--database",
        required=True,
        help="Database name"
    )

    query_parser.add_argument(
        "--sql",
        required=True,
        help="SQL SELECT statement"
    )

    execute_parser = db_subparsers.add_parser(
        "execute",
        help="Execute INSERT, UPDATE or DELETE"
    )

    execute_parser.add_argument(
        "--database",
        required=True,
        help="Database name"
    )

    execute_parser.add_argument(
        "--sql",
        required=True,
        help="SQL modification statement"
    )

    drop_parser = db_subparsers.add_parser(
        "drop",
        help="Drop a database"
    )

    drop_parser.add_argument(
        "name",
        help="Database name to drop"
    )

    drop_parser.add_argument(
        "--confirm",
        required=True,
        help="Type the database name to confirm deletion"
    )

    args = parser.parse_args()

    try:
        if args.command == "cluster":

            if args.cluster_command == "status":

                result = get_status(args.node)

                print(json.dumps(
                    result,
                    ensure_ascii=False,
                    indent=4
                ))

                return 0

            elif args.cluster_command in ("start", "stop"):

                result = manage_cluster(
                    action=args.cluster_command,
                    node=args.node,
                    confirm=args.confirm
                )

                print(json.dumps(
                    result,
                    ensure_ascii=False,
                    indent=4
                ))

                return 0 if result["success"] else 1

        elif args.command == "status":

            if args.raw:
                env = build_env()
                ctl = shutil.which(
                    "opentenbase_ctl",
                    path=env["PATH"]
                )

                if not ctl:
                    raise RuntimeError(
                        "Cannot find opentenbase_ctl"
                    )

                command = [ctl, "status"]

                if args.node:
                    command.extend([
                        "--node", args.node
                    ])

                process = subprocess.run(
                    command,
                    cwd=CTL_DIR,
                    env=env,
                    universal_newlines=True,
                    timeout=30
                )

                print(process.stdout or "")

                if process.stderr:
                    print(process.stderr, file=sys.stderr)

                return process.returncode

            result = get_status(args.node)

            print(json.dumps(
                result,
                ensure_ascii=False,
                indent=4
            ))

            return 0

        elif args.command == "nodes":

            result = get_nodes(
                node_type=args.type,
                node_status=args.status
            )

            print(json.dumps(
                result,
                ensure_ascii=False,
                indent=4
            ))

            return 0

        elif args.command == "table":

            if args.table_command == "list":

                result = get_table_list(args.database)

                print(json.dumps(
                    result,
                    ensure_ascii=False,
                    indent=4
                ))

                return 0

            elif args.table_command == "create":

                result = create_table(
                    database=args.database,
                    sql=args.sql
                )

                print(json.dumps(
                    result,
                    ensure_ascii=False,
                    indent=4
                ))

                return 0

        elif args.command == "user":

            if args.user_command == "list":
                result = get_user_list()

            elif args.user_command == "create":
                result = create_user(args.name)

            elif args.user_command == "drop":
                result = drop_user(
                    args.name,
                    args.confirm
                )

            print(json.dumps(
                result,
                ensure_ascii=False,
                indent=4
            ))

            return 0

        elif args.command == "permission":

            if args.permission_command == "list":
                result = get_permission_list(
                    database=args.database,
                    user=args.user,
                    table=args.table
                )

            elif args.permission_command == "grant":
                result = grant_permission(
                    database=args.database,
                    table=args.table,
                    user=args.user,
                    privilege=args.privilege
                )

            elif args.permission_command == "revoke":
                result = revoke_permission(
                    database=args.database,
                    table=args.table,
                    user=args.user,
                    privilege=args.privilege
                )

            print(json.dumps(
                result,
                ensure_ascii=False,
                indent=4
            ))

            return 0 if (
                not isinstance(result, dict)
                or result.get("success", False)
            ) else 1

        elif args.command == "logs":

            if args.logs_command == "show":

                result = show_logs(
                    log_file=args.file,
                    lines=args.lines,
                    level=args.level,
                    keyword=args.keyword
                )

                print(json.dumps(
                    result,
                    ensure_ascii=False,
                    indent=4
                ))

                return 0 if result["success"] else 1

        elif args.command == "db":

            if args.db_command == "list":

                result = get_database_list()

                print(json.dumps(
                    result,
                    ensure_ascii=False,
                    indent=4
                ))

                return 0

            elif args.db_command == "create":

                result = create_database(args.name)

                print(json.dumps(
                    result,
                    ensure_ascii=False,
                    indent=4
                ))

                return 0

            elif args.db_command == "tables":

                result = get_table_list(args.database)

                print(json.dumps(
                    result,
                    ensure_ascii=False,
                    indent=4
                ))

                return 0

            elif args.db_command == "query":

                result = query_database(
                    database=args.database,
                    sql=args.sql
                )

                print(json.dumps(
                    result,
                    ensure_ascii=False,
                    indent=4
                ))

                return 0

            elif args.db_command == "execute":

                result = execute_database(
                    database=args.database,
                    sql=args.sql
                )

                print(json.dumps(
                    result,
                    ensure_ascii=False,
                    indent=4
                ))

                return 0

            elif args.db_command == "drop":

                result = drop_database(
                    name=args.name,
                    confirm_name=args.confirm
                )

                print(json.dumps(
                    result,
                    ensure_ascii=False,
                    indent=4
                ))

                return 0

    except Exception as error:
        print(json.dumps({
            "success": False,
            "error": str(error)
        }, ensure_ascii=False, indent=4))

        return 1


if __name__ == "__main__":
    sys.exit(main())

