"""Explicit packaging gate for a completed schema2 DUT. MPL-2.0.

This gate certifies canonical ownership, artifact completeness and provenance
consistency.  It does not infer hardware correctness from Markdown or files.
"""
from .common import UcvError, contained, digest, file_hash, read
from .layout import testbench_name, testbench_path
from .workspace import check, metadata, selected_duts


PLACEHOLDER_PREFIXES = (
    '状态：草稿',
    'TODO',
    '待设计确认',
    '待验证确认',
    '尚未实现验证',
    'Replace this placeholder',
)
def _nested(value, dotted):
    current = value
    for part in dotted.split('.'):
        if not isinstance(current, dict) or part not in current:
            raise KeyError(dotted)
        current = current[part]
    return current


def _file_artifact(root, relative, role):
    path = contained(root, relative)
    if not path.is_file() or path.is_symlink():
        raise UcvError(f'{role} must be one regular file: {relative}')
    return {'role': role, 'path': relative, 'sha256': file_hash(path), 'bytes': path.stat().st_size}


def _tree_artifact(root, relative):
    path = contained(root, relative)
    if not path.is_dir() or path.is_symlink():
        raise UcvError(f'testbench must be one real directory: {relative}')
    files=[]
    for candidate in sorted(path.rglob('*')):
        if candidate.is_symlink():
            raise UcvError(f'testbench contains a symbolic link: {candidate.relative_to(root)}')
        if candidate.is_file() and not {'__pycache__', '.pytest_cache'} & set(candidate.relative_to(path).parts):
            files.append({'path':str(candidate.relative_to(path)), 'sha256':file_hash(candidate)})
    if not files:
        raise UcvError(f'testbench contains no files: {relative}')
    return {'role':'testbench', 'path':relative, 'sha256':digest(files), 'files':len(files)}


def _placeholder(path):
    text=path.read_text(errors='replace')
    prefix=text[:1200]
    return len(text.strip())<400 or any(marker in prefix for marker in PLACEHOLDER_PREFIXES)


def _accept_one(suite, dut, meta):
    errors=[]
    entry=meta['duts'].get(dut,{})
    spec=suite.recipe['duts'][dut]
    label=f'{suite.name}/{dut}'
    if meta['schema']!=2:
        return {'suite':suite.name,'dut':dut,'status':'FAIL','errors':[f'{label}: acceptance requires workspace schema2'],
                'artifacts':[]}

    expected_design=f'docs/spec/design/{dut}.md'
    expected_verification=f'docs/spec/verification/{dut}.md'
    expected={'design_spec':expected_design,'verification_spec':expected_verification}
    for role,path in expected.items():
        value=entry.get(role)
        if value!=path:
            errors.append(f'{label}: {role} must register the single canonical file {path}')
    source_manifest=entry.get('source_manifest')
    if not isinstance(source_manifest,str) or not source_manifest:
        errors.append(f'{label}: register exactly one source_manifest in workspace.json')
    elif not source_manifest.startswith('manifest/') or not source_manifest.endswith('.json'):
        errors.append(f'{label}: source_manifest must be one JSON file under manifest/')

    try:testbench=testbench_name(dut,entry,meta['schema'])
    except UcvError as error:
        errors.append(f'{label}: {error}');testbench=None
    binding=entry.get('binding',{})
    if not isinstance(binding,dict) or binding.get('verification_state')!='implemented':
        errors.append(f'{label}: binding.verification_state must be implemented before acceptance')
    if isinstance(binding,dict):
        if binding.get('observed_baseline')!=suite.baseline['name']:
            errors.append(f'{label}: binding observed_baseline must match {suite.baseline["name"]}')
        if binding.get('observed_top')!=spec['top']:
            errors.append(f'{label}: binding observed_top must match {spec["top"]}')
        if binding.get('availability')!='present':
            errors.append(f'{label}: binding availability must be present')

    manifest=None
    if isinstance(source_manifest,str) and source_manifest:
        try:
            path=contained(suite.path,source_manifest)
            manifest=read(path) if path.is_file() else None
            if manifest is None:errors.append(f'{label}: missing source manifest {source_manifest}')
        except UcvError as error:errors.append(f'{label}: {error}')
    acceptance=manifest.get('ucv_acceptance') if isinstance(manifest,dict) else None
    if manifest is not None and not isinstance(acceptance,dict):
        errors.append(f'{label}: source manifest must contain ucv_acceptance object')
    if isinstance(acceptance,dict):
        identities={
            'schema':1,
            'suite':suite.name,
            'dut':dut,
            'module_id':entry.get('module_id'),
            'top':spec['top'],
        }
        for key,wanted in identities.items():
            if acceptance.get(key)!=wanted:
                errors.append(f'{label}: ucv_acceptance.{key} must equal {wanted!r}')
        baseline=acceptance.get('baseline')
        wanted_baseline={'name':suite.baseline['name'],'commit':suite.baseline['commit'],
                         'config':suite.baseline['design']['config']}
        if baseline!=wanted_baseline:
            errors.append(f'{label}: ucv_acceptance.baseline must match the effective suite baseline')
        artifacts=acceptance.get('artifacts')
        wanted_artifacts={'testbench':testbench_path(dut,entry,2) if testbench else None,
                          'design_spec':expected_design,'verification_spec':expected_verification}
        if artifacts!=wanted_artifacts:
            errors.append(f'{label}: ucv_acceptance.artifacts must match workspace canonical paths')
        specs=acceptance.get('spec_status')
        if specs!={'design':'complete','verification':'complete'}:
            errors.append(f'{label}: ucv_acceptance.spec_status must mark both specs complete')
        for flag in ('lineage_complete','node_mapping_complete','same_dut_increments_consolidated'):
            if acceptance.get(flag) is not True:
                errors.append(f'{label}: ucv_acceptance.{flag} must be true')
        for field,kind in (('lineage_path','lineage'),('node_mapping_path','node mapping')):
            dotted=acceptance.get(field)
            if not isinstance(dotted,str) or not dotted:
                errors.append(f'{label}: ucv_acceptance.{field} must identify manifest {kind}')
                continue
            try:value=_nested(manifest,dotted)
            except KeyError:
                errors.append(f'{label}: {field} does not resolve: {dotted}');continue
            if not value:
                errors.append(f'{label}: {kind} at {dotted} must be nonempty')
            if field=='lineage_path' and (not isinstance(value,list) or any(
                    not isinstance(row,dict) or not (row.get('task') or row.get('id')) for row in value)):
                errors.append(f'{label}: lineage must be a list of task records')
        if not isinstance(acceptance.get('semantic_verdict'),str) or not acceptance['semantic_verdict']:
            errors.append(f'{label}: ucv_acceptance.semantic_verdict must state the evidence-bounded verdict')
        if not isinstance(acceptance.get('scope'),str) or not acceptance['scope']:
            errors.append(f'{label}: ucv_acceptance.scope must state what the gate does and does not certify')

    artifacts=[]
    if not errors:
        try:
            artifacts=[_tree_artifact(suite.path,testbench_path(dut,entry,2))]
            for role,relative in (('design_spec',expected_design),('verification_spec',expected_verification),
                                  ('source_manifest',source_manifest)):
                artifact=_file_artifact(suite.path,relative,role)
                artifacts.append(artifact)
                path=contained(suite.path,relative)
                if role in {'design_spec','verification_spec'} and _placeholder(path):
                    errors.append(f'{label}: {role} still begins with the initialization draft or is too small')
        except UcvError as error:errors.append(f'{label}: {error}')

    return {'suite':suite.name,'dut':dut,'status':'FAIL' if errors else 'PASS',
            'semantic_verdict':acceptance.get('semantic_verdict') if isinstance(acceptance,dict) else None,
            'errors':errors,'artifacts':artifacts}


def accept(project, suites, duts):
    """Validate merge artifacts for explicitly selected completed DUTs."""
    structural=check(project,suites)
    errors=[f'structure: {message}' for message in structural['errors']]
    rows=[]
    for suite in suites:
        meta=metadata(suite)
        selected=selected_duts(suite,duts)
        manifests={}
        for key,entry in meta['duts'].items():
            path=entry.get('source_manifest')
            if path:manifests.setdefault(path,[]).append(key)
        for path,owners in manifests.items():
            if len(owners)>1:errors.append(f'{suite.name}: source manifest {path} is shared by '+', '.join(owners))
        identities={}
        manifest_dir=suite.path/'manifest'
        for path in sorted(manifest_dir.glob('*.json')) if manifest_dir.is_dir() else []:
            try:value=read(path)
            except UcvError as error:errors.append(str(error));continue
            envelope=value.get('ucv_acceptance') if isinstance(value,dict) else None
            if isinstance(envelope,dict):
                identity=(envelope.get('suite'),envelope.get('dut'))
                identities.setdefault(identity,[]).append(str(path.relative_to(suite.path)))
        for key in selected:
            duplicates=identities.get((suite.name,key),[])
            if len(duplicates)>1:
                errors.append(f'{suite.name}/{key}: multiple acceptance source manifests: '+', '.join(duplicates))
            row=_accept_one(suite,key,meta)
            rows.append(row);errors.extend(row['errors'])
    return {'status':'FAIL' if errors else 'PASS','scope':'dut-artifact-acceptance',
            'certifies':['canonical schema2 ownership','complete canonical specs','provenance consistency','artifact hashes'],
            'does_not_certify':['hardware correctness','semantic approval beyond the recorded verdict'],
            'errors':errors,'notices':structural['notices'],'duts':rows}
