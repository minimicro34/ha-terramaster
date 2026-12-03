/* Dependency-free smoke tests for the bundled Lovelace card. */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const source = fs.readFileSync(path.join(__dirname,'../../custom_components/terramaster/www/terramaster-card.js'),'utf8');
const registered = new Map();
class HTMLElement { attachShadow(){const elements=new Map();this.shadowRoot={innerHTML:'',querySelectorAll:()=>[],getElementById:(id)=>{if(!elements.has(id))elements.set(id,{addEventListener(){},textContent:'',disabled:false});return elements.get(id);}};return this.shadowRoot;} }
const context={HTMLElement,customElements:{get:k=>registered.get(k),define:(k,v)=>registered.set(k,v)},window:{customCards:[]}};
vm.runInNewContext(source,context,{filename:'terramaster-card.js'});
const Card=registered.get('terramaster-card');
assert.ok(Card,'custom element registered');
assert.equal(context.window.customCards.length,1);
const card=new Card();
card.setConfig({entity_prefix:'sensor.my_nas'});
card.hass={states:{'sensor.my_nas_cpu_usage':{state:'22',attributes:{friendly_name:'CPU'}},'sensor.other_cpu_usage':{state:'90',attributes:{}}}};
assert.match(card.shadowRoot.innerHTML,/22/);
assert.doesNotMatch(card.shadowRoot.innerHTML,/90/);
assert.equal(card.getCardSize(),6);
assert.equal(Card.getStubConfig().type,'custom:terramaster-card');
console.log('TerraMaster card smoke tests passed');

const { test } = require('node:test');

function createCard(config = {}) {
  const instance = new Card();
  instance.setConfig(config);
  return instance;
}

test('details are collapsed initially and retain expanded state', () => {
  const instance = createCard({entity_prefix:'sensor.my_nas'});
  instance.hass={states:{
    'sensor.my_nas_disk_1_state':{state:'healthy',attributes:{friendly_name:'Disk 1'}},
    'sensor.my_nas_cpu_usage':{state:'22',attributes:{}}
  }};
  assert.match(instance.shadowRoot.innerHTML, /<details class="accordion"/);
  assert.doesNotMatch(instance.shadowRoot.innerHTML, /data-section="Disques et SMART" open/);
  instance.shadowRoot.querySelectorAll=()=>[{dataset:{section:'Disques et SMART'}}];
  instance.hass={states:{
    'sensor.my_nas_disk_1_state':{state:'healthy',attributes:{friendly_name:'Disk 1'}},
    'sensor.my_nas_cpu_usage':{state:'25',attributes:{}}
  }};
  assert.match(instance.shadowRoot.innerHTML, /data-section="Disques et SMART" open/);
});

test('escapes malicious entity values and clamps progress bars', () => {
  const instance=createCard({entity_prefix:'sensor.my_nas'});
  instance.hass={states:{
    'sensor.my_nas_cpu_usage':{state:'150',attributes:{}},
    'sensor.my_nas_model':{state:'<img src=x onerror=alert(1)>',attributes:{}}
  }};
  assert.match(instance.shadowRoot.innerHTML, /width:100%/);
  assert.doesNotMatch(instance.shadowRoot.innerHTML, /<img src=x/);
  assert.match(instance.shadowRoot.innerHTML, /&lt;img/);
});

test('share link is requested only on click and navigates to signed path', async () => {
  const instance=createCard({entry_id:'nas-entry'});
  let request;
  instance.hass={states:{},callWS:async (data)=>{
    request=data;
    return {service_response:{url:'/api/terramaster/share?entry_id=nas-entry&authSig=abc'}};
  }};
  const tab={location:{assign(url){tab.target=url;}},close(){tab.closed=true;}};
  context.window.open=()=>tab;
  context.window.location={origin:'https://ha.example'};
  context.URL=URL;
  await instance.openShares();
  assert.equal(request.domain,'terramaster');
  assert.equal(request.service,'get_share_link');
  assert.equal(request.return_response,true);
  assert.equal(request.service_data.entry_id,'nas-entry');
  assert.equal(tab.target,'https://ha.example/api/terramaster/share?entry_id=nas-entry&authSig=abc');
});

test('invalid signed link is rejected and popup is closed', async () => {
  const instance=createCard();
  instance.hass={states:{},callWS:async()=>({url:'https://untrusted.example/steal'})};
  const tab={close(){tab.closed=true;}};
  context.window.open=()=>tab;
  await instance.openShares();
  assert.equal(tab.closed,true);
  assert.match(instance.shadowRoot.getElementById('error').textContent,/invalide/);
});

test('Sections dashboard uses full-width grid options', () => {
  const instance=createCard();
  assert.deepEqual(JSON.parse(JSON.stringify(instance.getGridOptions())),{columns:'full',min_columns:6,rows:'auto'});
});

test('registry discovers French entity IDs using stable unique IDs and isolates NAS entries', async () => {
  const instance=createCard({entry_id:'nas-one'});
  const states={
    'sensor.studio_nas_nico_utilisation_processeur':{state:'23',attributes:{}},
    'sensor.disk_sdb_etat':{state:'healthy',attributes:{friendly_name:'Disk sdb'}},
    'sensor.network_eth0_debit_entrant':{state:'12',attributes:{}},
    'sensor.other_nas_cpu':{state:'99',attributes:{}}
  };
  const entries=[
    {entity_id:'sensor.studio_nas_nico_utilisation_processeur',platform:'terramaster',config_entry_id:'nas-one',unique_id:'nas.local:9222_cpu_usage'},
    {entity_id:'sensor.disk_sdb_etat',platform:'terramaster',config_entry_id:'nas-one',unique_id:'nas.local:9222_disk_sdb_state'},
    {entity_id:'sensor.network_eth0_debit_entrant',platform:'terramaster',config_entry_id:'nas-one',unique_id:'nas.local:9222_network_eth0_received_rate'},
    {entity_id:'sensor.other_nas_cpu',platform:'terramaster',config_entry_id:'nas-two',unique_id:'other_cpu_usage'}
  ];
  instance.hass={states,callWS:async req=>req.type==='config/entity_registry/list'?entries:[]};
  await new Promise(resolve=>setImmediate(resolve));
  assert.match(instance.shadowRoot.innerHTML,/>23 %</);
  assert.match(instance.shadowRoot.innerHTML,/Disk sdb/);
  assert.match(instance.shadowRoot.innerHTML,/Réseau/);
  assert.doesNotMatch(instance.shadowRoot.innerHTML,/>99 %</);
});

test('formats large capacities and numeric values without excessive decimals', () => {
  const instance=createCard({entry_id:'nas-one'});
  instance._registryEntries=[
    {entity_id:'sensor.disk_sdb_capacite',unique_id:'nas_disk_sdb_size'},
    {entity_id:'sensor.network_eth0_debit_entrant',unique_id:'nas_network_eth0_receive_rate'}
  ];
  instance.hass={states:{
    'sensor.disk_sdb_capacite':{state:'1000.204886016',attributes:{friendly_name:'Disk capacity',unit_of_measurement:'GB'}},
    'sensor.network_eth0_debit_entrant':{state:'0.43456789',attributes:{friendly_name:'Incoming rate',unit_of_measurement:'Mbit/s'}}
  }};
  assert.match(instance.shadowRoot.innerHTML,/1 To/);
  assert.match(instance.shadowRoot.innerHTML,/0,43 Mbit\/s/);
  assert.doesNotMatch(instance.shadowRoot.innerHTML,/1000\.204886016/);
});

test('formats NAS uptime and localized disk operating days as durations', () => {
  const instance=createCard({entity_prefix:'sensor.my_nas'});
  instance.hass={states:{
    'sensor.my_nas_uptime':{state:'24.58',attributes:{}},
    'sensor.my_nas_disk_sdb_runtime':{state:'3976.29',attributes:{friendly_name:'DISK sdb Durée de fonctionnement',unit_of_measurement:'d'}}
  }};
  assert.match(instance.shadowRoot.innerHTML,/24 j 13 h 55 min/);
  assert.match(instance.shadowRoot.innerHTML,/3976 j 6 h 58 min/);
  assert.doesNotMatch(instance.shadowRoot.innerHTML,/24,58 j/);
});


test('shows explicit unsupported counters without creating numeric entities', () => {
  const instance=createCard({entry_id:'nas-one'});
  instance._registryEntries=[
    {entity_id:'sensor.disk_sdb_modele',unique_id:'nas_disk_sdb_model'},
    {entity_id:'sensor.disk_sdc_modele',unique_id:'nas_disk_sdc_model'},
    {entity_id:'sensor.disk_sdc_donnees_lues',unique_id:'nas_disk_sdc_total_read_aabb'}
  ];
  instance.hass={language:'fr',states:{
    'sensor.disk_sdb_modele':{state:'WD Red',attributes:{friendly_name:'DISK sdb',total_read_support:'not_supported',total_written_support:'not_supported'}},
    'sensor.disk_sdc_modele':{state:'WD Red',attributes:{friendly_name:'DISK sdc',total_read_support:'supported',total_written_support:'unknown'}},
    'sensor.disk_sdc_donnees_lues':{state:'3263.5',attributes:{friendly_name:'DISK sdc Données lues',unit_of_measurement:'GB'}}
  }};
  assert.equal((instance.shadowRoot.innerHTML.match(/Non supporté/g)||[]).length,2);
  assert.match(instance.shadowRoot.innerHTML,/3,26 To/);
  assert.match(instance.shadowRoot.innerHTML,/Indéterminé/);
});

test('unsupported counter label follows Home Assistant language', () => {
  const instance=createCard({entity_prefix:'sensor.my_nas'});
  instance.hass={language:'en',states:{
    'sensor.my_nas_disk_sdb_model':{state:'WD Red',attributes:{total_read_support:'not_supported'}}
  }};
  assert.match(instance.shadowRoot.innerHTML,/Not supported/);
  assert.doesNotMatch(instance.shadowRoot.innerHTML,/Non supporté/);
});


test('groups lifetime placeholders with their disk and omits system disk counters', () => {
  const instance=createCard({entry_id:'nas-one'});
  const model=(name,read,written)=>({state:'WD Red',attributes:{
    friendly_name:name,total_read_support:read,total_written_support:written
  }});
  const fixture=[
    ['sensor.disk_sdb_modele','nas_disk_sdb_model',model('DISK sdb Modèle','not_supported','not_supported')],
    ['sensor.disk_sdc_modele','nas_disk_sdc_model',model('DISK sdc Modèle','supported','supported')],
    ['sensor.system_disk_sda_modele','nas_disk_sda_model',model('System disk sda Modèle','unknown','unknown')],
    ['sensor.disk_sdb_role','nas_disk_sdb_role',{state:'user',attributes:{}}],
    ['sensor.disk_sdc_role','nas_disk_sdc_role',{state:'user',attributes:{}}],
    ['sensor.system_disk_sda_role','nas_disk_sda_role',{state:'system',attributes:{}}],
    ['sensor.disk_sdc_lues','nas_disk_sdc_total_read_aabb',{state:'3263.5',attributes:{friendly_name:'DISK sdc Données lues',unit_of_measurement:'GB'}}],
    ['sensor.disk_sdb_temperature','nas_disk_sdb_temperature',{state:'23',attributes:{friendly_name:'DISK sdb Température'}}],
    ['sensor.disk_sdc_ecrites','nas_disk_sdc_total_written_aabb',{state:'18127.3',attributes:{friendly_name:'DISK sdc Données écrites',unit_of_measurement:'GB'}}]
  ];
  instance._registryEntries=fixture.map(([entity_id,unique_id])=>({entity_id,unique_id}));
  instance.hass={language:'fr',states:Object.fromEntries(fixture.map(([id,,state])=>[id,state]))};
  const html=instance.shadowRoot.innerHTML;
  assert.equal((html.match(/Non supporté/g)||[]).length,2);
  assert.doesNotMatch(html,/Indéterminé/);
  assert.doesNotMatch(html,/DISK sdb Modèle<small>Données/);
  assert.match(html,/DISK sdb Données lues<\/div><span>Non supporté/);
  assert.match(html,/DISK sdb Données écrites<\/div><span>Non supporté/);
  assert.ok(html.indexOf('DISK sdb Température')<html.indexOf('DISK sdb Données lues'));
  assert.ok(html.indexOf('DISK sdb Données écrites')<html.indexOf('DISK sdc Modèle'));
  assert.match(html,/3,26 To/);
  assert.match(html,/18,13 To/);
  assert.match(html,/Disques et SMART \(11\)/);
});
