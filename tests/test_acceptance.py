"""Completed-DUT artifact acceptance is explicit and stricter than ucv check. MPL-2.0."""
from pathlib import Path

from ucv.acceptance import accept
from ucv.cli import main
from ucv.common import read, write
from ucv.config import Project
from ucv.documents import refresh_work_index
from ucv.layout import refresh_readmes
from ucv.workspace import initialize


def accepted_project(root):
    write(root/'ucv.json',{'baseline':'test','suites':{},'profiles':{'public':[]}})
    write(root/'dependencies/versions.json',{})
    write(root/'baselines/test.json',{
        'name':'test','repository':'https://example.test/repo.git','commit':'a'*40,
        'visibility':'public','recursive_submodules':[],'patches':[],'firtool_options':[],
        'design':{'top':'top.TopMain','config':'DefaultConfig','num_cores':1,'chisel_args':[]},
        'tools':{'mill':'1','chisel':'2','firtool':'3','java':'17'},
    })
    project=Project(root)
    path=Path(initialize(project,'demo','frontend','leaf','Leaf','LeafDut'))
    project=Project(root);suite=project.suite('demo')
    design='''# Leaf design contract

## Scope and baseline

This canonical contract fixes the tested top, legal request domain, reset behavior,
sampling edge, response ownership and the evidence boundary for the locked baseline.

## Requirements

REQ-001 defines request acceptance. REQ-002 defines response data. REQ-003 defines
reset isolation. Each requirement has an owner, an independent source and an open-item
disposition. Hardware correctness remains bounded by the recorded execution evidence.
'''
    verification='''# Leaf verification contract

## Scope and traceability

REQ-001 is checked by a typed transaction and an independent expected value. REQ-002
is checked over the complete response. REQ-003 has reset, recovery and stale-state
controls. The testbench separates transactions, environment, model, checker, coverage
and tests and records the selected native result without expanding its conclusion.

## Completion boundary

The package is complete for repository integration. Product and system conclusions
remain limited to the semantic verdict and open items recorded in the source manifest.
'''
    (path/'docs/spec/design/leaf.md').write_text(design)
    (path/'docs/spec/verification/leaf.md').write_text(verification)
    meta=read(path/'workspace.json')
    entry=meta['duts']['leaf']
    entry['module_id']='M-123456789abc'
    entry['source_manifest']='manifest/leaf-source.json'
    entry['binding']={'observed_baseline':'test','observed_top':'Leaf',
                      'availability':'present','verification_state':'implemented'}
    write(path/'workspace.json',meta)
    write(path/'manifest/leaf-source.json',{
        'history':[{'task':'task-000001','outcome':'succeeded'}],
        'integration':{'node_mapping':{'preserved':1,'status':'complete'}},
        'ucv_acceptance':{
            'schema':1,'suite':'demo','dut':'leaf','module_id':'M-123456789abc','top':'Leaf',
            'baseline':{'name':'test','commit':'a'*40,'config':'DefaultConfig'},
            'artifacts':{'testbench':'testbenches/leaf','design_spec':'docs/spec/design/leaf.md',
                         'verification_spec':'docs/spec/verification/leaf.md'},
            'spec_status':{'design':'complete','verification':'complete'},
            'lineage_path':'history','lineage_complete':True,
            'node_mapping_path':'integration.node_mapping','node_mapping_complete':True,
            'same_dut_increments_consolidated':True,'semantic_verdict':'INCOMPLETE',
            'scope':'Certifies canonical packaging and provenance; not hardware correctness.',
        },
    })
    refresh_readmes(project,suite,meta,True)
    refresh_work_index(project,suite,meta,True)
    return project,suite


def test_accept_completed_schema2_dut_emits_all_artifact_hashes(tmp_path,capsys):
    project,suite=accepted_project(tmp_path)
    result=accept(project,[suite],['leaf'])
    assert result['status']=='PASS'
    row=result['duts'][0]
    assert [item['role'] for item in row['artifacts']]==[
        'testbench','design_spec','verification_spec','source_manifest']
    assert all(len(item['sha256'])==64 for item in row['artifacts'])
    assert main(['--root',str(tmp_path),'accept','demo','--dut','leaf'])==0
    output=capsys.readouterr().out
    assert 'PASS (DUT artifact acceptance)' in output
    assert 'design_spec: docs/spec/design/leaf.md sha256=' in output


def test_accept_rejects_initialization_draft_even_when_manifest_claims_complete(tmp_path):
    project,suite=accepted_project(tmp_path)
    path=suite.path/'docs/spec/design/leaf.md'
    path.write_text('# Leaf design\n\n状态：草稿，待设计确认。\n\n'+'draft\n'*100)
    result=accept(project,[suite],['leaf'])
    assert result['status']=='FAIL'
    assert any('still begins with the initialization draft' in error for error in result['errors'])


def test_accept_rejects_manifest_identity_mismatch_and_duplicate(tmp_path):
    project,suite=accepted_project(tmp_path)
    path=suite.path/'manifest/leaf-source.json'
    manifest=read(path)
    manifest['ucv_acceptance']['top']='OtherLeaf'
    write(path,manifest)
    duplicate={**manifest,'ucv_acceptance':{**manifest['ucv_acceptance'],'top':'Leaf'}}
    write(suite.path/'manifest/leaf-second.json',duplicate)
    result=accept(project,[suite],['leaf'])
    assert result['status']=='FAIL'
    assert any('multiple acceptance source manifests' in error for error in result['errors'])
    assert any('ucv_acceptance.top' in error for error in result['errors'])


def test_accept_requires_one_registered_main_spec_and_source_manifest(tmp_path):
    project,suite=accepted_project(tmp_path)
    meta=read(suite.path/'workspace.json')
    meta['duts']['leaf']['design_spec']=['docs/spec/design/leaf.md','docs/spec/design/README.md']
    meta['duts']['leaf'].pop('source_manifest')
    write(suite.path/'workspace.json',meta)
    result=accept(project,[suite],['leaf'])
    assert result['status']=='FAIL'
    assert any('single canonical file' in error for error in result['errors'])
    assert any('register exactly one source_manifest' in error for error in result['errors'])
