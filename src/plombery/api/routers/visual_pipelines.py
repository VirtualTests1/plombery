from typing import List, Optional, Dict, Any, Set
from datetime import datetime
from fastapi import APIRouter, HTTPException, Depends, Query, Request
from pydantic import BaseModel
import json

from plombery.api.authentication import NeedsAuth, get_current_user
from plombery.api.dependencies import PermissionRequired, require_team_context
from plombery.auth.permissions import Resource, Action
from plombery.database import models
from plombery.database.schemas import (
    VisualPipeline as VisualPipelineSchema,
    VisualPipelineCreate, VisualPipelineUpdate,
    VisualPipelineExport, ValidationResult, ValidationError,
    CanvasNode, CanvasEdge, TriggerConfig,
    AuditLogCreate
)
from plombery.database.repository import (
    get_visual_pipeline, get_visual_pipeline_by_pipeline_id,
    list_visual_pipelines, create_visual_pipeline, update_visual_pipeline,
    delete_visual_pipeline, create_audit_log
)


router = APIRouter(
    prefix="/visual-pipelines",
    tags=["Visual Pipelines"],
    dependencies=[NeedsAuth],
)


class NodeTypeInfo(BaseModel):
    type: str
    name: str
    description: str
    category: str
    icon: Optional[str] = None
    default_config: Dict[str, Any]


NODE_TYPES: List[NodeTypeInfo] = [
    NodeTypeInfo(
        type="python_script",
        name="Python Script",
        description="Execute a Python script",
        category="script",
        icon="python",
        default_config={
            "script": "",
            "requirements": [],
            "timeout": 300,
            "env_vars": {}
        }
    ),
    NodeTypeInfo(
        type="http_request",
        name="HTTP Request",
        description="Make an HTTP request",
        category="network",
        icon="http",
        default_config={
            "method": "GET",
            "url": "",
            "headers": {},
            "body": "",
            "timeout": 30,
            "follow_redirects": True,
            "auth_type": "none",
            "auth_config": {}
        }
    ),
    NodeTypeInfo(
        type="sql_query",
        name="SQL Query",
        description="Execute SQL query against database",
        category="database",
        icon="database",
        default_config={
            "connection_string": "",
            "query": "",
            "parameters": {},
            "timeout": 60,
            "fetch_mode": "all"
        }
    ),
    NodeTypeInfo(
        type="shell_command",
        name="Shell Command",
        description="Execute shell command",
        category="script",
        icon="terminal",
        default_config={
            "command": "",
            "args": [],
            "working_dir": "",
            "timeout": 300,
            "env_vars": {}
        }
    ),
    NodeTypeInfo(
        type="start",
        name="Start",
        description="Pipeline entry point",
        category="flow",
        icon="play",
        default_config={}
    ),
    NodeTypeInfo(
        type="end",
        name="End",
        description="Pipeline exit point",
        category="flow",
        icon="stop",
        default_config={}
    ),
    NodeTypeInfo(
        type="condition",
        name="Condition",
        description="Conditional branch",
        category="flow",
        icon="split",
        default_config={
            "expression": "",
            "true_branch": "",
            "false_branch": ""
        }
    ),
    NodeTypeInfo(
        type="parallel",
        name="Parallel",
        description="Execute tasks in parallel",
        category="flow",
        icon="parallel",
        default_config={
            "max_concurrency": 5
        }
    ),
    NodeTypeInfo(
        type="wait",
        name="Wait",
        description="Wait for specified time",
        category="flow",
        icon="clock",
        default_config={
            "seconds": 10,
            "until": None
        }
    ),
    NodeTypeInfo(
        type="email",
        name="Send Email",
        description="Send email notification",
        category="notification",
        icon="mail",
        default_config={
            "to": [],
            "cc": [],
            "bcc": [],
            "subject": "",
            "body": "",
            "is_html": False,
            "attachments": []
        }
    ),
    NodeTypeInfo(
        type="webhook",
        name="Webhook",
        description="Trigger webhook",
        category="network",
        icon="webhook",
        default_config={
            "url": "",
            "method": "POST",
            "headers": {},
            "payload": {},
            "secret": ""
        }
    ),
]


@router.get("/node-types", response_model=List[NodeTypeInfo])
def get_available_node_types():
    return NODE_TYPES


@router.get("/", response_model=List[VisualPipelineSchema])
def list_team_visual_pipelines(
    include_inactive: bool = Query(False, description="Include inactive pipelines"),
    user: models.User = Depends(get_current_user),
    team_id: int = Depends(require_team_context),
    permissions: set = Depends(PermissionRequired(Resource.VISUAL_PIPELINE, Action.READ))
):
    pipelines = list_visual_pipelines(team_id=team_id, include_inactive=include_inactive)
    return [VisualPipelineSchema.model_validate(p) for p in pipelines]


@router.get("/{pipeline_id}", response_model=VisualPipelineSchema)
def get_visual_pipeline_by_id(
    pipeline_id: int,
    user: models.User = Depends(get_current_user),
    team_id: int = Depends(require_team_context),
    permissions: set = Depends(PermissionRequired(Resource.VISUAL_PIPELINE, Action.READ))
):
    pipeline = get_visual_pipeline(pipeline_id)
    if not pipeline:
        raise HTTPException(404, "Visual pipeline not found")
    
    if pipeline.team_id != team_id:
        raise HTTPException(404, "Visual pipeline not found")
    
    return VisualPipelineSchema.model_validate(pipeline)


@router.post("/", response_model=VisualPipelineSchema)
def create_new_visual_pipeline(
    data: VisualPipelineCreate,
    user: models.User = Depends(get_current_user),
    team_id: int = Depends(require_team_context),
    permissions: set = Depends(PermissionRequired(Resource.VISUAL_PIPELINE, Action.CREATE))
):
    existing = get_visual_pipeline_by_pipeline_id(data.pipeline_id, team_id=team_id)
    if existing:
        raise HTTPException(400, "Pipeline with this ID already exists")
    
    validation_result = validate_pipeline_config(data.nodes, data.edges)
    if not validation_result.valid:
        raise HTTPException(400, detail={
            "message": "Pipeline configuration has errors",
            "errors": [e.model_dump() for e in validation_result.errors]
        })
    
    pipeline = create_visual_pipeline(data, team_id=team_id, created_by=user.id)
    
    create_audit_log(
        data=AuditLogCreate(
            action="create",
            resource="visual_pipeline",
            resource_id=str(pipeline.id),
            description=f"Created visual pipeline: {pipeline.name}"
        ),
        user_id=user.id,
        team_id=team_id
    )
    
    return VisualPipelineSchema.model_validate(pipeline)


@router.put("/{pipeline_id}", response_model=VisualPipelineSchema)
def update_visual_pipeline_by_id(
    pipeline_id: int,
    data: VisualPipelineUpdate,
    user: models.User = Depends(get_current_user),
    team_id: int = Depends(require_team_context),
    permissions: set = Depends(PermissionRequired(Resource.VISUAL_PIPELINE, Action.UPDATE))
):
    pipeline = get_visual_pipeline(pipeline_id)
    if not pipeline:
        raise HTTPException(404, "Visual pipeline not found")
    
    if pipeline.team_id != team_id:
        raise HTTPException(404, "Visual pipeline not found")
    
    if data.nodes is not None and data.edges is not None:
        validation_result = validate_pipeline_config(data.nodes, data.edges)
        if not validation_result.valid:
            raise HTTPException(400, detail={
                "message": "Pipeline configuration has errors",
                "errors": [e.model_dump() for e in validation_result.errors]
            })
    
    updated_pipeline = update_visual_pipeline(pipeline_id, data, updated_by=user.id)
    
    create_audit_log(
        data=AuditLogCreate(
            action="update",
            resource="visual_pipeline",
            resource_id=str(pipeline_id),
            description=f"Updated visual pipeline: {pipeline.name}"
        ),
        user_id=user.id,
        team_id=team_id
    )
    
    return VisualPipelineSchema.model_validate(updated_pipeline)


@router.delete("/{pipeline_id}")
def delete_visual_pipeline_by_id(
    pipeline_id: int,
    user: models.User = Depends(get_current_user),
    team_id: int = Depends(require_team_context),
    permissions: set = Depends(PermissionRequired(Resource.VISUAL_PIPELINE, Action.DELETE))
):
    pipeline = get_visual_pipeline(pipeline_id)
    if not pipeline:
        raise HTTPException(404, "Visual pipeline not found")
    
    if pipeline.team_id != team_id:
        raise HTTPException(404, "Visual pipeline not found")
    
    pipeline_name = pipeline.name
    delete_visual_pipeline(pipeline_id)
    
    create_audit_log(
        data=AuditLogCreate(
            action="delete",
            resource="visual_pipeline",
            resource_id=str(pipeline_id),
            description=f"Deleted visual pipeline: {pipeline_name}"
        ),
        user_id=user.id,
        team_id=team_id
    )
    
    return {"message": "Visual pipeline deleted successfully"}


@router.post("/{pipeline_id}/validate", response_model=ValidationResult)
def validate_pipeline(
    pipeline_id: int,
    user: models.User = Depends(get_current_user),
    team_id: int = Depends(require_team_context),
    permissions: set = Depends(PermissionRequired(Resource.VISUAL_PIPELINE, Action.READ))
):
    pipeline = get_visual_pipeline(pipeline_id)
    if not pipeline:
        raise HTTPException(404, "Visual pipeline not found")
    
    if pipeline.team_id != team_id:
        raise HTTPException(404, "Visual pipeline not found")
    
    return validate_pipeline_config(pipeline.nodes, pipeline.edges)


@router.post("/validate", response_model=ValidationResult)
def validate_pipeline_config_direct(
    nodes: List[CanvasNode],
    edges: List[CanvasEdge],
    user: models.User = Depends(get_current_user),
    permissions: set = Depends(PermissionRequired(Resource.VISUAL_PIPELINE, Action.READ))
):
    return validate_pipeline_config(nodes, edges)


@router.get("/{pipeline_id}/export", response_model=VisualPipelineExport)
def export_visual_pipeline(
    pipeline_id: int,
    user: models.User = Depends(get_current_user),
    team_id: int = Depends(require_team_context),
    permissions: set = Depends(PermissionRequired(Resource.VISUAL_PIPELINE, Action.READ))
):
    pipeline = get_visual_pipeline(pipeline_id)
    if not pipeline:
        raise HTTPException(404, "Visual pipeline not found")
    
    if pipeline.team_id != team_id:
        raise HTTPException(404, "Visual pipeline not found")
    
    create_audit_log(
        data=AuditLogCreate(
            action="export",
            resource="visual_pipeline",
            resource_id=str(pipeline_id),
            description=f"Exported visual pipeline: {pipeline.name}"
        ),
        user_id=user.id,
        team_id=team_id
    )
    
    return VisualPipelineExport(
        pipeline_id=pipeline.pipeline_id,
        name=pipeline.name,
        description=pipeline.description,
        nodes=pipeline.nodes,
        edges=pipeline.edges,
        params_schema=pipeline.params_schema,
        triggers=pipeline.triggers,
        exported_at=datetime.utcnow()
    )


@router.get("/{pipeline_id}/export/code")
def export_visual_pipeline_as_code(
    pipeline_id: int,
    user: models.User = Depends(get_current_user),
    team_id: int = Depends(require_team_context),
    permissions: set = Depends(PermissionRequired(Resource.VISUAL_PIPELINE, Action.READ))
):
    pipeline = get_visual_pipeline(pipeline_id)
    if not pipeline:
        raise HTTPException(404, "Visual pipeline not found")
    
    if pipeline.team_id != team_id:
        raise HTTPException(404, "Visual pipeline not found")
    
    code = generate_python_code_from_visual_pipeline(pipeline)
    
    create_audit_log(
        data=AuditLogCreate(
            action="export",
            resource="visual_pipeline",
            resource_id=str(pipeline_id),
            description=f"Exported visual pipeline as code: {pipeline.name}"
        ),
        user_id=user.id,
        team_id=team_id
    )
    
    return {
        "filename": f"{pipeline.pipeline_id}.py",
        "code": code
    }


def validate_pipeline_config(nodes: List[CanvasNode], edges: List[CanvasEdge]) -> ValidationResult:
    errors: List[ValidationError] = []
    warnings: List[ValidationError] = []
    
    if not nodes:
        errors.append(ValidationError(
            type="empty_pipeline",
            message="Pipeline has no nodes"
        ))
        return ValidationResult(valid=False, errors=errors)
    
    node_ids = {node.id for node in nodes}
    node_types = {node.id: node.data.node_type for node in nodes}
    
    start_nodes = [node for node in nodes if node.data.node_type == "start"]
    if len(start_nodes) == 0:
        warnings.append(ValidationError(
            type="no_start_node",
            message="Pipeline has no start node"
        ))
    elif len(start_nodes) > 1:
        errors.append(ValidationError(
            type="multiple_start_nodes",
            message=f"Pipeline has {len(start_nodes)} start nodes, only one is allowed"
        ))
    
    for edge in edges:
        if edge.source not in node_ids:
            errors.append(ValidationError(
                type="invalid_edge",
                message=f"Edge references non-existent source node: {edge.source}",
                edge_id=edge.id
            ))
        if edge.target not in node_ids:
            errors.append(ValidationError(
                type="invalid_edge",
                message=f"Edge references non-existent target node: {edge.target}",
                edge_id=edge.id
            ))
    
    if not has_cycle(nodes, edges):
        pass
    else:
        errors.append(ValidationError(
            type="cycle_detected",
            message="Pipeline contains a cycle"
        ))
    
    for node in nodes:
        node_errors = validate_node_config(node)
        errors.extend(node_errors)
    
    for node in nodes:
        if node.data.node_type not in {"start", "end"}:
            has_incoming = any(edge.target == node.id for edge in edges)
            has_outgoing = any(edge.source == node.id for edge in edges)
            
            if not has_incoming:
                warnings.append(ValidationError(
                    type="unreachable_node",
                    message=f"Node '{node.data.label}' has no incoming connections",
                    node_id=node.id
                ))
            if not has_outgoing:
                warnings.append(ValidationError(
                    type="dangling_node",
                    message=f"Node '{node.data.label}' has no outgoing connections",
                    node_id=node.id
                ))
    
    return ValidationResult(
        valid=len(errors) == 0,
        errors=errors,
        warnings=warnings
    )


def has_cycle(nodes: List[CanvasNode], edges: List[CanvasEdge]) -> bool:
    node_ids = {node.id for node in nodes}
    adjacency: Dict[str, List[str]] = {node_id: [] for node_id in node_ids}
    
    for edge in edges:
        if edge.source in adjacency and edge.target in adjacency:
            adjacency[edge.source].append(edge.target)
    
    WHITE, GRAY, BLACK = 0, 1, 2
    color = {node_id: WHITE for node_id in node_ids}
    
    def dfs(node_id: str) -> bool:
        color[node_id] = GRAY
        for neighbor in adjacency.get(node_id, []):
            if color[neighbor] == GRAY:
                return True
            if color[neighbor] == WHITE:
                if dfs(neighbor):
                    return True
        color[node_id] = BLACK
        return False
    
    for node_id in node_ids:
        if color[node_id] == WHITE:
            if dfs(node_id):
                return True
    return False


def validate_node_config(node: CanvasNode) -> List[ValidationError]:
    errors: List[ValidationError] = []
    node_type = node.data.node_type
    config = node.data.config
    
    if node_type == "python_script":
        if not config.get("script"):
            errors.append(ValidationError(
                type="invalid_config",
                message="Python script node has no script content",
                node_id=node.id
            ))
    
    elif node_type == "http_request":
        url = config.get("url", "")
        if not url:
            errors.append(ValidationError(
                type="invalid_config",
                message="HTTP request node has no URL",
                node_id=node.id
            ))
        method = config.get("method", "GET")
        if method not in {"GET", "POST", "PUT", "DELETE", "PATCH", "HEAD", "OPTIONS"}:
            errors.append(ValidationError(
                type="invalid_config",
                message=f"Invalid HTTP method: {method}",
                node_id=node.id
            ))
    
    elif node_type == "sql_query":
        query = config.get("query", "")
        if not query:
            errors.append(ValidationError(
                type="invalid_config",
                message="SQL query node has no query",
                node_id=node.id
            ))
        if not config.get("connection_string"):
            errors.append(ValidationError(
                type="invalid_config",
                message="SQL query node has no connection string",
                node_id=node.id
            ))
    
    elif node_type == "shell_command":
        command = config.get("command", "")
        if not command:
            errors.append(ValidationError(
                type="invalid_config",
                message="Shell command node has no command",
                node_id=node.id
            ))
    
    elif node_type == "email":
        to = config.get("to", [])
        if not to:
            errors.append(ValidationError(
                type="invalid_config",
                message="Email node has no recipients",
                node_id=node.id
            ))
        if not config.get("subject"):
            errors.append(ValidationError(
                type="invalid_config",
                message="Email node has no subject",
                node_id=node.id
            ))
    
    return errors


def generate_python_code_from_visual_pipeline(pipeline: models.VisualPipeline) -> str:
    nodes = {node["id"]: node for node in pipeline.nodes} if pipeline.nodes else {}
    edges = pipeline.edges or []
    
    code_lines = [
        '"""',
        f"Auto-generated pipeline: {pipeline.name}",
        f"Description: {pipeline.description or 'No description'}",
        f"Generated from visual pipeline: {pipeline.pipeline_id}",
        '"""',
        "",
        "from plombery import pipeline, task, get_logger",
        "from typing import Any, Dict, Optional",
        "",
    ]
    
    node_order = topological_sort(pipeline.nodes, edges)
    
    for node_id in node_order:
        node = nodes.get(node_id)
        if not node:
            continue
        
        node_data = node.get("data", {})
        node_type = node_data.get("node_type", "")
        config = node_data.get("config", {})
        label = node_data.get("label", node_id)
        
        if node_type == "python_script":
            script = config.get("script", "")
            code_lines.extend([
                f"@task",
                f"def {node_id}(params: Optional[Dict[str, Any]] = None) -> Any:",
                f'    """{label}"""',
                f"    logger = get_logger()",
            ])
            
            for line in script.split("\n"):
                code_lines.append(f"    {line}" if line else "    pass")
            
            code_lines.extend(["", ""])
        
        elif node_type == "http_request":
            method = config.get("method", "GET")
            url = config.get("url", "")
            headers = config.get("headers", {})
            body = config.get("body", "")
            
            code_lines.extend([
                f"@task",
                f"def {node_id}(params: Optional[Dict[str, Any]] = None) -> Any:",
                f'    """{label} - HTTP {method}"""'
            ])
            
            if headers or body:
                code_lines.extend([
                    f"    import httpx",
                    f"    logger = get_logger()",
                    f"",
                    f'    logger.info("Executing HTTP {method} request to {url}")',
                    f"",
                    f"    with httpx.Client() as client:",
                    f"        response = client.request(",
                    f'            "{method}",',
                    f'            "{url}",',
                ])
                
                if headers:
                    code_lines.append(f"            headers={headers},")
                if body:
                    code_lines.append(f'            content=b"""{body}""",')
                
                code_lines.extend([
                    f"        )",
                    f"        response.raise_for_status()",
                    f"        return response.json() if response.headers.get('content-type', '').startswith('application/json') else response.text",
                ])
            else:
                code_lines.append(f"    pass  # TODO: Implement HTTP {method} request to {url}")
            
            code_lines.extend(["", ""])
        
        elif node_type == "sql_query":
            query = config.get("query", "")
            connection_string = config.get("connection_string", "")
            
            code_lines.extend([
                f"@task",
                f"def {node_id}(params: Optional[Dict[str, Any]] = None) -> Any:",
                f'    """{label} - SQL Query"""'
            ])
            
            if query and connection_string:
                code_lines.extend([
                    f"    import sqlalchemy",
                    f"    logger = get_logger()",
                    f"",
                    f'    logger.info("Executing SQL query")',
                    f"",
                    f'    engine = sqlalchemy.create_engine("{connection_string}")',
                    f"    with engine.connect() as conn:",
                    f"        result = conn.execute(sqlalchemy.text(",
                    f'            """{query}"""'
                    f"        ), params)",
                    f"        return [dict(row) for row in result]",
                ])
            else:
                code_lines.append(f"    pass  # TODO: Implement SQL query")
            
            code_lines.extend(["", ""])
        
        elif node_type == "shell_command":
            command = config.get("command", "")
            args = config.get("args", [])
            working_dir = config.get("working_dir", "")
            
            code_lines.extend([
                f"@task",
                f"def {node_id}(params: Optional[Dict[str, Any]] = None) -> Any:",
                f'    """{label} - Shell Command"""'
            ])
            
            if command:
                code_lines.extend([
                    f"    import subprocess",
                    f"    import shlex",
                    f"    logger = get_logger()",
                    f"",
                    f'    logger.info("Executing shell command: {command}")',
                    f"",
                    f'    cmd = shlex.split("{command}")',
                ])
                
                if args:
                    code_lines.append(f"    cmd.extend({args})")
                
                code_lines.extend([
                    f"    result = subprocess.run(",
                    f"        cmd,",
                    f"        capture_output=True,",
                    f"        text=True,",
                ])
                
                if working_dir:
                    code_lines.append(f'        cwd="{working_dir}",')
                
                code_lines.extend([
                    f"    )",
                    f"    result.check_returncode()",
                    f"    return result.stdout",
                ])
            else:
                code_lines.append(f"    pass  # TODO: Implement shell command")
            
            code_lines.extend(["", ""])
    
    task_order = [nid for nid in node_order if nodes.get(nid, {}).get("data", {}).get("node_type") not in {"start", "end"}]
    
    code_lines.extend([
        f"@pipeline(",
        f'    id="{pipeline.pipeline_id}",',
        f'    name="{pipeline.name}",',
    ])
    
    if pipeline.description:
        code_lines.append(f'    description="{pipeline.description}",')
    
    if pipeline.triggers:
        code_lines.append("    triggers=[")
        for trigger in pipeline.triggers:
            code_lines.append(f'        # TODO: Add trigger: {trigger.get("name", "")}')
        code_lines.append("    ],")
    
    code_lines.extend([
        f")",
        f"def {pipeline.pipeline_id.replace('-', '_')}(params: Optional[Dict[str, Any]] = None):",
    ])
    
    for i, node_id in enumerate(task_order):
        if i == 0:
            code_lines.append(f"    result = {node_id}(params)")
        else:
            code_lines.append(f"    result = {node_id}(result)")
    
    code_lines.extend([
        f"    return result",
        "",
    ])
    
    return "\n".join(code_lines)


def topological_sort(nodes: List[CanvasNode], edges: List[CanvasEdge]) -> List[str]:
    node_ids = [node.get("id") for node in nodes] if isinstance(nodes, list) else []
    adjacency: Dict[str, List[str]] = {nid: [] for nid in node_ids}
    in_degree: Dict[str, int] = {nid: 0 for nid in node_ids}
    
    for edge in edges:
        source = edge.source if hasattr(edge, 'source') else edge.get('source')
        target = edge.target if hasattr(edge, 'target') else edge.get('target')
        
        if source in adjacency and target in adjacency:
            adjacency[source].append(target)
            in_degree[target] += 1
    
    queue = [nid for nid in node_ids if in_degree[nid] == 0]
    result = []
    
    while queue:
        node_id = queue.pop(0)
        result.append(node_id)
        
        for neighbor in adjacency[node_id]:
            in_degree[neighbor] -= 1
            if in_degree[neighbor] == 0:
                queue.append(neighbor)
    
    for nid in node_ids:
        if nid not in result:
            result.append(nid)
    
    return result
