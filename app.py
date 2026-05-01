from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
import subprocess, os, uuid, threading, json, glob, re

app = Flask(__name__, static_folder='frontend', static_url_path='')
CORS(app)

OPENLANE_DIR = os.path.expanduser('~/OpenLane')
DOCKER_IMAGE = 'ghcr.io/the-openroad-project/openlane:ff5509f65b17bfa4068d5336495ab1718987ff69-amd64'
jobs = {}

def run_flow(job_id, design_name, verilog_code, config):
    try:
        design_dir = os.path.join(OPENLANE_DIR, 'designs', design_name)
        src_dir = os.path.join(design_dir, 'src')
        os.makedirs(src_dir, exist_ok=True)
        with open(os.path.join(src_dir, design_name + '.v'), 'w') as f:
            f.write(verilog_code)
        with open(os.path.join(design_dir, 'config.json'), 'w') as f:
            json.dump(config, f, indent=4)
        jobs[job_id]['log'] += '[INFO] Files written to ' + design_dir + '\n'
        jobs[job_id]['log'] += '[INFO] Starting Docker flow (5-10 mins)...\n\n'
        home = os.path.expanduser('~')
        ciel = os.path.join(home, '.ciel')
        cmd = (
            'docker run --rm '
            + '-v ' + OPENLANE_DIR + ':/openlane '
            + '-v ' + OPENLANE_DIR + '/designs:/openlane/install '
            + '-v ' + home + ':' + home + ' '
            + '-v ' + ciel + ':' + ciel + ' '
            + '-e PDK_ROOT=' + ciel + ' '
            + '-e PDK=sky130A '
            + '--network host '
            + '--security-opt seccomp=unconfined '
            + DOCKER_IMAGE + ' '
            + '/openlane/flow.tcl -design ' + design_name
        )
        jobs[job_id]['log'] += '[CMD] ' + cmd + '\n\n'
        proc = subprocess.Popen(cmd, shell=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1, cwd=OPENLANE_DIR)
        for line in iter(proc.stdout.readline, ''):
            clean = re.sub(r'\x1b\[[0-9;]*m', '', line)
            jobs[job_id]['log'] += clean
            if '[SUCCESS]' in clean:
                jobs[job_id]['success'] = True
        proc.wait()
        gds = glob.glob(os.path.join(OPENLANE_DIR, 'designs', design_name, 'runs', '*', 'results', 'final', 'gds', design_name + '.gds'))
        if gds:
            jobs[job_id]['gds_path'] = gds[-1]
            jobs[job_id]['log'] += '\n[INFO] GDS: ' + gds[-1] + '\n'
        jobs[job_id]['status'] = 'done'
    except Exception as e:
        jobs[job_id]['log'] += '\n[FATAL ERROR] ' + str(e) + '\n'
        jobs[job_id]['status'] = 'error'

@app.route('/')
def index():
    return send_from_directory('frontend', 'index.html')

@app.route('/api/run', methods=['POST'])
def run_design():
    data = request.json
    design_name = data.get('design_name', 'my_design').strip().replace(' ', '_')
    verilog_code = data.get('verilog_code', '')
    clock_port = data.get('clock_port', None)
    die_area = data.get('die_area', '0 0 100 100')
    fp_core_util = int(data.get('fp_core_util', 5))
    pl_target_density = float(data.get('pl_target_density', 0.3))
    if not verilog_code.strip():
        return jsonify({'error': 'Verilog code required'}), 400
    config = {'DESIGN_NAME': design_name, 'VERILOG_FILES': 'dir::src/' + design_name + '.v', 'CLOCK_PORT': clock_port, 'FP_CORE_UTIL': fp_core_util, 'PL_TARGET_DENSITY': pl_target_density, 'FP_SIZING': 'absolute', 'DIE_AREA': die_area}
    job_id = str(uuid.uuid4())[:8]
    jobs[job_id] = {'status': 'running', 'log': '', 'design_name': design_name, 'success': False, 'has_error': False, 'gds_path': None, 'metrics': None}
    t = threading.Thread(target=run_flow, args=(job_id, design_name, verilog_code, config))
    t.daemon = True
    t.start()
    return jsonify({'job_id': job_id})

@app.route('/api/status/<job_id>')
def get_status(job_id):
    if job_id not in jobs:
        return jsonify({'error': 'Job not found'}), 404
    job = jobs[job_id]
    return jsonify({'status': job['status'], 'log': job['log'], 'design_name': job['design_name'], 'success': job.get('success', False), 'has_error': job.get('has_error', False), 'has_gds': job.get('gds_path') is not None, 'metrics': job.get('metrics')})

@app.route('/api/jobs')
def list_jobs():
    return jsonify([{ 'job_id': jid, 'design_name': j['design_name'], 'status': j['status'], 'success': j.get('success', False)} for ji, j in jobs.items()][::-1])

if __name__ == '__main__':
    print('RTL2GDS Server running on http://localhost:5000')
    app.run(debug=False, port=5000, threaded=True)
