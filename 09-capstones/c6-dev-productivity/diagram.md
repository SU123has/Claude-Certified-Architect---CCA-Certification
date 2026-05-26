```mermaid
flowchart TD
    Task[DevTask\n+ intent + files] --> Lead[DeveloperLead\nOpus]
    Lead -->|intent=search| Search[Search subagent\nSonnet\nGrep • Glob • Read]
    Lead -->|intent=edit| Edit[Edit subagent\nSonnet\nRead • Edit • Write]
    Lead -->|intent=exec| Exec[Exec subagent\nSonnet\nBash]

    subgraph Dispatcher [tools_catalog HANDLERS]
        H_Grep[Grep] -->|hits| FS[(VirtualFS)]
        H_Glob[Glob] --> FS
        H_Read[Read] --> FS
        H_Edit[Edit] --> FS
        H_Write[Write] --> FS
        H_Bash[Bash\n+ whitelist] --> FS
    end

    Search --> H_Grep
    Search --> H_Glob
    Search --> H_Read
    Edit --> H_Read
    Edit --> H_Edit
    Edit --> H_Write
    Exec --> H_Bash

    H_Bash -->|cat/grep/ls/find| Reject{{wrong_tool error}}
    H_Write -->|existing file no ack| Reject

    Search --> Report[TaskReport\n+ tool trace]
    Edit --> Report
    Exec --> Report
    Reject --> Report

    MCP[(.mcp.json)] -->|"$VAR" substitute| Lead
    MCP -->|hardcoded secret| MCPReject{{mcp_invalid}}
```
