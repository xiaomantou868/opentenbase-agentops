---
name: opentenbase-ops
description: Operate OpenTenBase distributed database clusters through the AgentOps CLI. Use for cluster status, node management, database and table operations, SQL queries, user permissions, and database log inspection.
---

# OpenTenBase Operations Skill

## 1. Overview

This skill enables an AI Agent to operate OpenTenBase
through the OpenTenBase AgentOps CLI.

The system consists of three components:

- Agent: Understands user requests and selects operations.
- Skill: Provides operational instructions and command references.
- CLI: Executes actual OpenTenBase operations.

## 2. Environment

Project directory:

/data/opentenbase/opentenbase-agent

CLI entry point:

/data/opentenbase/opentenbase-agent/otb.py

Python interpreter:

/data/opentenbase/opentenbase-agent/venv/bin/python

Command execution format:

/data/opentenbase/opentenbase-agent/venv/bin/python \
/data/opentenbase/opentenbase-agent/otb.py

The execution environment must have access to the
OpenTenBase installation and cluster.

## 3. When to Use This Skill

Use this skill when users request:

- Inspecting cluster status
- Starting or stopping cluster nodes
- Listing database nodes
- Listing, creating or deleting databases
- Listing or creating tables
- Querying database records
- Modifying database records
- Managing database users and roles
- Granting or revoking permissions
- Inspecting and filtering database logs

## 4. Execution Workflow

Follow this workflow:

1. Understand the user's request.
2. Identify the corresponding CLI operation.
3. Read references/COMMANDS.md when command syntax is needed.
4. Validate required parameters.
5. Execute the CLI command.
6. Capture stdout, stderr and process exit code.
7. Parse the JSON output.
8. Check the actual execution result.
9. Explain the result to the user.

Never claim success without checking the execution result.

## 5. Operation Mapping

| User Intent | CLI Command |
|---|---|
| Cluster status | cluster status |
| Cluster start | cluster start |
| Cluster stop | cluster stop |
| List nodes | nodes |
| List databases | db list |
| Create database | db create |
| Delete database | db drop |
| List tables | table list |
| Create table | table create |
| Query data | db query |
| Modify data | db execute |
| List users | user list |
| Create user | user create |
| Delete user | user drop |
| List permissions | permission list |
| Grant permission | permission grant |
| Revoke permission | permission revoke |
| Inspect logs | logs show |

## 6. Safety Rules

### Read-only operations

These operations normally do not modify database state:

- cluster status
- nodes
- db list
- table list
- db query
- user list
- permission list
- logs show

Execute them when requested.

### Database modifications

The following operations modify database state:

- db create
- db drop
- table create
- db execute
- user create
- user drop
- permission grant
- permission revoke

Only execute modifications when the user's intent
and target objects are clear.

### Cluster operations

Cluster start and stop require an explicit target:

- --all
- --node NODE

They also require a matching confirmation phrase.

For the entire cluster:

START opentenbase01
STOP opentenbase01

For a specific node:

START 192.168.173.129:11003
STOP 192.168.173.129:11003

Never silently change a node-level operation into
a cluster-wide operation.

### Database deletion

The database drop command requires:

--confirm DATABASE_NAME

Never delete protected system databases.

### User deletion

The user drop command requires explicit username confirmation.

### SQL execution

Use db query for SELECT statements.

Use db execute for INSERT, UPDATE and DELETE statements.

UPDATE and DELETE must include a WHERE condition.

Do not execute multiple SQL statements in one request.

Never use db execute for arbitrary DDL statements.

## 7. Result Interpretation

### Cluster status

Check:

- cluster
- version
- summary.total
- summary.running
- summary.stopped
- summary.unknown
- health
- data_consistent

A healthy cluster should have all nodes running.

A degraded cluster requires further inspection.

### SQL query

Return actual rows from the CLI output.

An empty array means no matching rows were returned.

### Database logs

Check:

- log_file
- total_records
- matched_records
- returned
- invalid_records
- records

Explain WARNING, ERROR and FATAL messages using
their actual contents.

Do not assume every WARNING indicates a database failure.

### Error handling

If the command fails:

- Report the actual error.
- Do not fabricate execution results.
- Do not claim the operation succeeded.
- Suggest an appropriate diagnostic step.

## 8. Command Reference

For detailed command syntax and examples, read:

references/COMMANDS.md

## 9. Important Constraints

- Do not invent CLI commands or arguments.
- Do not bypass the CLI to perform database operations.
- Do not modify CLI source code during normal operations.
- Do not expose credentials or secrets.
- Always use actual execution results.

## 10. Agent Execution Contract

All CLI commands must be executed using the configured
Python virtual environment.

Project directory:

/data/opentenbase/opentenbase-agent

Python interpreter:

/data/opentenbase/opentenbase-agent/venv/bin/python

CLI entry point:

/data/opentenbase/opentenbase-agent/otb.py

Command execution requirements:

1. Execute commands from the project directory.
2. Use the configured Python interpreter.
3. Capture stdout, stderr and process exit code.
4. Parse JSON output when available.
5. Check both process exit code and returned result.
6. Never claim success without actual execution evidence.

Example:

/data/opentenbase/opentenbase-agent/venv/bin/python \
/data/opentenbase/opentenbase-agent/otb.py \
cluster status

The CLI may return different JSON structures:

- Object: cluster status and operation results.
- Array: node lists, database query results and other lists.
- Error object: failed operations.

Do not assume every successful response contains
the same JSON fields.

If an operation times out, inspect the actual database
or cluster state before retrying it.

## 11. Post-operation Verification

When practical, verify state-changing operations
using read-only CLI commands.

Examples:

| Operation | Verification |
|---|---|
| Create database | db list |
| Create table | table list |
| Create user | user list |
| Grant permission | permission list |
| Revoke permission | permission list |
| Start or stop node | cluster status |

A successful process exit code alone should not
replace verification when the actual state matters.

Never fabricate verification results.

## 12. Supported Operation Boundaries

Only use commands documented in references/COMMANDS.md.

Current limitations:

- Table deletion is not implemented.
- User password management is not implemented.
- db execute only supports INSERT, UPDATE and DELETE.
- db query is intended for SELECT statements.
- UPDATE and DELETE require a WHERE condition.
- Multiple SQL statements are not supported.
- Permission management currently supports SELECT,
  INSERT, UPDATE and DELETE.

Do not invent unsupported commands or parameters.

If a requested operation is not supported,
explain the limitation instead of bypassing the CLI.

For state-changing operations, follow the confirmation
requirements enforced by the actual CLI.

When the user's intent and target are explicit,
use the required confirmation arguments without
adding unnecessary confirmation steps.

