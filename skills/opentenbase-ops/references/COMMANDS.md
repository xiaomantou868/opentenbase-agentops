# OpenTenBase AgentOps CLI Command Reference

This document describes the actual CLI commands
supported by the current otb.py implementation.

All commands are executed from the project directory
using the active Python virtual environment.


## Command: otb.py

```text
usage: otb.py [-h] {cluster,status,nodes,table,user,permission,logs,db} ...

OpenTenBase Agent CLI

positional arguments:
  {cluster,status,nodes,table,user,permission,logs,db}
    cluster             Cluster management
    status              Show cluster status
    nodes               List and filter cluster nodes
    table               Table management
    user                User and role management
    permission          Table permission management
    logs                Database log management
    db                  Database management

optional arguments:
  -h, --help            show this help message and exit
```

## Command: cluster

```text
usage: otb.py cluster [-h] {status,start,stop} ...

positional arguments:
  {status,start,stop}
    status             Show cluster status
    start              Start or stop cluster
    stop               Start or stop cluster

optional arguments:
  -h, --help           show this help message and exit
```

## Command: cluster status

```text
usage: otb.py cluster status [-h] [--node NODE]

optional arguments:
  -h, --help   show this help message and exit
  --node NODE  Specify a node
```

## Command: cluster start

```text
usage: otb.py cluster start [-h] (--all | --node NODE) --confirm CONFIRM

optional arguments:
  -h, --help         show this help message and exit
  --all              Target the entire cluster
  --node NODE        Target a specified node or node group
  --confirm CONFIRM  Confirmation phrase
```

## Command: cluster stop

```text
usage: otb.py cluster stop [-h] (--all | --node NODE) --confirm CONFIRM

optional arguments:
  -h, --help         show this help message and exit
  --all              Target the entire cluster
  --node NODE        Target a specified node or node group
  --confirm CONFIRM  Confirmation phrase
```

## Command: status

```text
usage: otb.py status [-h] [--node NODE] [--raw]

optional arguments:
  -h, --help   show this help message and exit
  --node NODE  Specify a node
  --raw        Show original output
```

## Command: nodes

```text
usage: otb.py nodes [-h] [--type {cn,dn,gtm}]
                    [--status {running,stopped,unknown}]

optional arguments:
  -h, --help            show this help message and exit
  --type {cn,dn,gtm}    Filter by node type
  --status {running,stopped,unknown}
                        Filter by node status
```

## Command: table

```text
usage: otb.py table [-h] {list,create} ...

positional arguments:
  {list,create}
    list         List database tables
    create       Create database table

optional arguments:
  -h, --help     show this help message and exit
```

## Command: table list

```text
usage: otb.py table list [-h] --database DATABASE

optional arguments:
  -h, --help           show this help message and exit
  --database DATABASE  Database name
```

## Command: table create

```text
usage: otb.py table create [-h] --database DATABASE --sql SQL

optional arguments:
  -h, --help           show this help message and exit
  --database DATABASE  Database name
  --sql SQL            CREATE TABLE statement
```

## Command: user

```text
usage: otb.py user [-h] {list,create,drop} ...

positional arguments:
  {list,create,drop}
    list              List users and roles
    create            Create login user
    drop              Drop a user

optional arguments:
  -h, --help          show this help message and exit
```

## Command: user list

```text
usage: otb.py user list [-h]

optional arguments:
  -h, --help  show this help message and exit
```

## Command: user create

```text
usage: otb.py user create [-h] name

positional arguments:
  name        Username

optional arguments:
  -h, --help  show this help message and exit
```

## Command: user drop

```text
usage: otb.py user drop [-h] --confirm CONFIRM name

positional arguments:
  name               Username

optional arguments:
  -h, --help         show this help message and exit
  --confirm CONFIRM  Type username to confirm deletion
```

## Command: permission

```text
usage: otb.py permission [-h] {list,grant,revoke} ...

positional arguments:
  {list,grant,revoke}
    list               List user table permissions
    grant              Grant or revoke table permission
    revoke             Grant or revoke table permission

optional arguments:
  -h, --help           show this help message and exit
```

## Command: permission list

```text
usage: otb.py permission list [-h] --database DATABASE --user USER
                              [--table TABLE]

optional arguments:
  -h, --help           show this help message and exit
  --database DATABASE
  --user USER
  --table TABLE
```

## Command: permission grant

```text
usage: otb.py permission grant [-h] --database DATABASE --table TABLE --user
                               USER --privilege {SELECT,INSERT,UPDATE,DELETE}

optional arguments:
  -h, --help            show this help message and exit
  --database DATABASE
  --table TABLE
  --user USER
  --privilege {SELECT,INSERT,UPDATE,DELETE}
```

## Command: permission revoke

```text
usage: otb.py permission revoke [-h] --database DATABASE --table TABLE --user
                                USER --privilege {SELECT,INSERT,UPDATE,DELETE}

optional arguments:
  -h, --help            show this help message and exit
  --database DATABASE
  --table TABLE
  --user USER
  --privilege {SELECT,INSERT,UPDATE,DELETE}
```

## Command: logs

```text
usage: otb.py logs [-h] {show} ...

positional arguments:
  {show}
    show      Show and filter database logs

optional arguments:
  -h, --help  show this help message and exit
```

## Command: logs show

```text
usage: otb.py logs show [-h] [--file FILE] [--lines LINES] [--level LEVEL]
                        [--keyword KEYWORD]

optional arguments:
  -h, --help         show this help message and exit
  --file FILE        Specify CSV log file
  --lines LINES      Number of recent records (default: 20)
  --level LEVEL      Filter by log level, e.g. WARNING or ERROR
  --keyword KEYWORD  Search keyword in log message
```

## Command: db

```text
usage: otb.py db [-h] {list,create,tables,query,execute,drop} ...

positional arguments:
  {list,create,tables,query,execute,drop}
    list                List databases
    create              Create database
    tables              List database tables
    query               Execute SQL SELECT query
    execute             Execute INSERT, UPDATE or DELETE
    drop                Drop a database

optional arguments:
  -h, --help            show this help message and exit
```

## Command: db list

```text
usage: otb.py db list [-h]

optional arguments:
  -h, --help  show this help message and exit
```

## Command: db create

```text
usage: otb.py db create [-h] name

positional arguments:
  name        New database name

optional arguments:
  -h, --help  show this help message and exit
```

## Command: db tables

```text
usage: otb.py db tables [-h] --database DATABASE

optional arguments:
  -h, --help           show this help message and exit
  --database DATABASE  Database name
```

## Command: db query

```text
usage: otb.py db query [-h] --database DATABASE --sql SQL

optional arguments:
  -h, --help           show this help message and exit
  --database DATABASE  Database name
  --sql SQL            SQL SELECT statement
```

## Command: db execute

```text
usage: otb.py db execute [-h] --database DATABASE --sql SQL

optional arguments:
  -h, --help           show this help message and exit
  --database DATABASE  Database name
  --sql SQL            SQL modification statement
```

## Command: db drop

```text
usage: otb.py db drop [-h] --confirm CONFIRM name

positional arguments:
  name               Database name to drop

optional arguments:
  -h, --help         show this help message and exit
  --confirm CONFIRM  Type the database name to confirm deletion
```
