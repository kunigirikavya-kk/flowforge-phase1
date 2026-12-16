# Python Workflow Engine

The engine uses NetworkX directed graphs for topological sorting, DAG validation and cycle detection.

`WorkflowGraph` builds a directed graph from workflow JSON, validates trigger and terminal nodes, detects cycles and identifies unreachable nodes.

`WorkflowExecutor` executes nodes asynchronously, maintains a dynamic `ExecutionContext`, loads node implementations from the plugin registry and enforces node/overall timeouts.

Thread pools are used for blocking I/O, process pools for CPU-intensive operations and asyncio for concurrent I/O. Celery and Redis remain the distributed execution mechanism for durable background work.
