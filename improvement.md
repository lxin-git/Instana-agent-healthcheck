获取所有的 agent monitoring issue：

{
  allEvents(
    first: 3
    filter: {eventSearchFilter: {domain: {event: {eventType: AGENT_MONITORING_ISSUE}}}}
  ) {
    edges {
      node {
        id
        eventState
        eventType
        problem {
          severity
          problemText
          fixSuggestion
        }
        entityDetails {
          ... on Infrastructure {
            id
            name
          }
        }
      }
    }
  }
}


根据 agent monitoring issue中的 entityDetails 里的id，找到host：
query MyQuery {
  allInfrastructure(filter: {snapshotIds: "FG8yk69jxH4unfbZW1b6OGjzN4g"}) {
    edges {
      node {
        id
        entityId {
          host
        }
      }
    }
  }
}

输出示例：
{
  "data": {
    "allInfrastructure": {
      "edges": [
        {
          "node": {
            "id": "FG8yk69jxH4unfbZW1b6OGjzN4g",
            "entityId": {
              "host": "00:00:0a:ff:fe:0b:64:c2"
            }
          }
        }
      ]
    }
  }
}



拿host 的 snapshotid 和 fqdn，和host（mac）
query MyQuery {
  allInfrastructure(filter: {plugin: {eq: "", contains: "host"}}) {
    edges {
      node {
        id
        entityId {
          host
          pluginId
        }
        name
      }
    }
  }
}


输出示例：
{
  "data": {
    "allInfrastructure": {
      "edges": [
        {
          "node": {
            "id": "ujUb50DuD-4sSS3-EK98vI8LIwE",
            "entityId": {
              "host": "22:22:0a:ff:fe:0e:4c:e9",
              "pluginId": "com.instana.forge.infrastructure.os.host.Host"
            },
            "name": "aj-ihs-trace-rootless-pod.dev.fyre.ibm.com"
          }
        },
        {
          "node": {
            "id": "gQGOoRq7MBekruzGSFL1RB9ugHM",
            "entityId": {
              "host": "16:8a:ef:ff:fe:b8:a1:65",
              "pluginId": "com.instana.forge.infrastructure.os.host.Host"
            },
            "name": "river.hursley.ibm.com"
          }
        },
        {
          "node": {
            "id": "dfARnDhbZPrPZZMx-gxkAfB8uIc",
            "entityId": {
              "host": "22:22:0a:ff:fe:0f:f4:39",
              "pluginId": "com.instana.forge.infrastructure.os.host.Host"
            },
            "name": "v1-9250098.dev.fyre.ibm.com"
          }
        },
        {
          "node": {
            "id": "si9FjG7rYg9e628mfCYIb7nhLG0",
            "entityId": {
              "host": "22:22:0a:ff:fe:0f:11:d6",
              "pluginId": "com.instana.forge.infrastructure.os.host.Host"
            },
            "name": "v1-9129265.dev.fyre.ibm.com"
          }
        },
        {
          "node": {
            "id": "INt8h4dm6d485FPilXAvROivokw",
            "entityId": {
              "host": "22:22:0a:ff:fe:10:0c:9c",
              "pluginId": "com.instana.forge.infrastructure.os.host.Host"
            },
            "name": "v1-9482456.dev.fyre.ibm.com"
          }
        },
        {
          "node": {
            "id": "2avWHgpAZTp6WS_Bc_3J1qFnYjI",
            "entityId": {
              "host": "00:15:5d:ff:fe:0c:7c:2c",
              "pluginId": "com.instana.forge.infrastructure.os.host.Host"
            },
            "name": "IBM-HSLK264"
          }
        },
        {
          "node": {
            "id": "tc_l4x9KNhs3Z15GWv-a5qTV9r8",
            "entityId": {
              "host": "22:22:0a:ff:fe:10:8b:5e",
              "pluginId": "com.instana.forge.infrastructure.os.host.Host"
            },
            "name": "rgk-win.dev.fyre.ibm.com"
          }
        },
        {
          "node": {
            "id": "GIR6YVFreKJoIm5zY6K909-YdSs",
            "entityId": {
              "host": "00:00:0a:ff:fe:0b:40:1c",
              "pluginId": "com.instana.forge.infrastructure.os.host.Host"
            },
            "name": "smplng-java-robotshtp1.fyre.ibm.com"
          }
        },
        {
          "node": {
            "id": "CWLqPjxLKIqhWjyRCBVpopyDLUM",
            "entityId": {
              "host": "00:00:0a:ff:fe:0b:28:ae",
              "pluginId": "com.instana.forge.infrastructure.os.host.Host"
            },
            "name": "hosssp1.fyre.ibm.com"
          }
        },
        {
          "node": {
            "id": "SqnZLoBBEZO4WwwIiCeLDk_lsVw",
            "entityId": {
              "host": "87bab74bfbb09aff",
              "pluginId": "com.instana.forge.infrastructure.os.host.Host"
            },
            "name": "worker1.pytracer-ocp.cp.fyre.ibm.com"
          }
        }
      ]
    }
  }
}