/* Run against actual extension source under Node with native actor doubles.
 * Real compositor/GTK event QA still requires the GNOME VM. */
const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');

let nextId=0;
class Actor {
    constructor(children=[]) {
        this.children=children; this.events=new Map(); this.mapped=true;
        this.scale_x=1; this.scale_y=1; this.translation_y=0; this.rotation_angle_z=0;
        this.pivot=[0,0]; this.history=[]; this.stage=true;
    }
    get_children(){return this.children;}
    get_stage(){return this.stage;}
    connect(signal,fn){const id=++nextId;this.events.set(id,{signal,fn});return id;}
    disconnect(id){assert(this.events.delete(id));}
    emit(signal){for(const e of [...this.events.values()])if(e.signal===signal)e.fn(this);}
    get_pivot_point(){return this.pivot;}
    set_pivot_point(x,y){this.pivot=[x,y];}
    ease(args){this.history.push(args);this.set(args);}
    set(args){for(const prop of ['scale_x','scale_y','translation_y','rotation_angle_z'])
        if(prop in args)this[prop]=args[prop];}
    remove_transition(){}
}
class Button extends Actor {
    constructor(id,style='overview-tile',delegate=false){
        const glyph=new Actor();super([glyph]);
        this.styles=style.split(' ');this.hover=false;this.pressed=false;
        this.app={get_id:()=>id};
        if(delegate)this._delegate={icon:{icon:glyph}};else this.icon={icon:glyph};
    }
    has_style_class_name(c){return this.styles.includes(c);}
    get glyph(){return this.icon?.icon || this._delegate.icon.icon;}
}
const root=new Actor();
const context={St:{Button},Main:{uiGroup:root},Extension:class {},
    Clutter:{AnimationMode:{EASE_OUT_CUBIC:1,EASE_OUT_QUAD:2}}};
let source=fs.readFileSync('packages/ood-gnome/dreams-shell.js','utf8');
source=source.replace(/^import .*;$/gm,'').replace('export default class DreamsShell','class DreamsShell');
vm.createContext(context);
const shell=vm.runInContext(source+'\nnew DreamsShell()',context);
let enabled=true;shell._desktop={get_boolean:()=>enabled};shell._motion=new Map();

const files=new Button('org.gnome.Nautilus.desktop');
const settings=new Button('org.gnome.Settings.desktop');
const camera=new Button('org.gnome.Snapshot.desktop');
const media=new Button('org.gnome.Showtime.desktop');
const bottles=new Button('com.usebottles.bottles.desktop');
const showApps=new Button('','show-apps',true);
root.children=[files,settings,camera,media,bottles,showApps];
shell._attachIconMotion();
assert.equal(shell._motion.size,6);
assert.equal(files.events.size,4);
shell._attachIconMotion();assert.equal(files.events.size,4); // no duplicate signals

const signature=b=>[b.glyph.scale_x,b.glyph.scale_y,b.glyph.translation_y,b.glyph.rotation_angle_z].join(',');
for(const btn of root.children){btn.hover=true;btn.emit('notify::hover');}
assert.equal(new Set([files,settings,camera,media,bottles].map(signature)).size,5);
assert.equal(files.scale_x,1); // no movement of input/hitbox
assert.equal(settings.glyph.rotation_angle_z,6);

files.pressed=true;files.emit('notify::pressed');assert(files.glyph.scale_y<1);
files.pressed=false;files.emit('notify::pressed');assert(files.glyph.translation_y<-4);
const callback=files.glyph.history.at(-1).onComplete;
callback();assert.equal(files.glyph.translation_y,-4); // overshoot returns to hover
files.pressed=true;files.emit('notify::pressed');
files.pressed=false;files.emit('notify::pressed');
const stale=files.glyph.history.at(-1).onComplete;
files.hover=false;files.emit('notify::hover');stale();
assert.equal(files.glyph.scale_x,1); // interruption never leaves an icon lifted
enabled=false;
for(const state of shell._motion.values())shell._syncIcon(state,false);
assert(root.children.every(b=>b.glyph.scale_x===1 && b.glyph.rotation_angle_z===0));

const old=settings.glyph; const replacement=new Actor();
settings.icon.icon=replacement;settings.children=[replacement];
shell._attachIconMotion();assert.equal(old.events.size,0);
assert.equal(shell._motion.get(settings).visual,replacement);
replacement.emit('destroy');assert(!shell._motion.has(settings));
assert.equal(settings.events.size,0);
for(const state of shell._motion.values())shell._unwatchIcon(state);
assert.equal(shell._motion.size,0);
assert.equal(files.glyph.pivot.join(','),'0,0');
console.log('Icon motion: hover, press, rebound, interruption, reduced motion, refresh, cleanup passed.');
