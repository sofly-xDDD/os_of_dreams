/* Original GNOME Shell integration; no private Apple implementation. */
import Clutter from 'gi://Clutter';
import Shell from 'gi://Shell';
import St from 'gi://St';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as PanelMenu from 'resource:///org/gnome/shell/ui/panelMenu.js';
import * as PopupMenu from 'resource:///org/gnome/shell/ui/popupMenu.js';

// Distinct restrained motion signatures. All distances are logical pixels.
const REST = [1, 1, 0, 0];
const MOTION = {
    lift:    {hover:[1.12,1.12,-4,0], press:[.95,.89,1,0], rebound:[1.16,1.08,-7,0], up:150, down:90, settle:170},
    tilt:    {hover:[1.08,1.08,-2,6], press:[.91,.91,0,-6], rebound:[1.10,1.10,-4,3], up:190, down:95, settle:195},
    focus:   {hover:[1.10,1.10,-2,0], press:[.86,.86,0,0], rebound:[1.15,1.15,-3,0], up:130, down:75, settle:145},
    hop:     {hover:[1.08,1.08,-5,0], press:[1.02,.87,2,0], rebound:[.98,1.15,-9,0], up:145, down:90, settle:190},
    elastic: {hover:[1.10,1.07,-3,-3],press:[1.04,.87,1,3],rebound:[.99,1.16,-5,-2],up:165, down:90, settle:205},
};
function motionProfile(actor) {
    if (actor.has_style_class_name('show-apps')) return MOTION.hop;
    if (actor.has_style_class_name('app-folder')) return MOTION.lift;
    const id = (actor.app?.get_id() || '').toLowerCase();
    if (/files|nautilus|folder|texteditor|terminal|console/.test(id)) return MOTION.lift;
    if (/settings|control-center|calculator|clock|monitor/.test(id)) return MOTION.tilt;
    if (/loupe|photos|camera|snapshot|firefox|browser|epiphany/.test(id)) return MOTION.focus;
    if (/media|music|showtime|totem|vlc|calendar|software/.test(id)) return MOTION.hop;
    if (/bottles|wine|steam|install/.test(id)) return MOTION.elastic;
    return Object.values(MOTION)[[...id].reduce((n,c)=>n+c.charCodeAt(0),0)%5];
}
const TRANSFORM = ['scale-x','scale-y','translation-y','rotation-angle-z'];

export default class DreamsShell extends Extension {
    enable() {
        if (this._menu) return;
        this._tracker = Shell.WindowTracker.get_default();
        this._desktop = new Gio.Settings({schema_id:'org.gnome.desktop.interface'});
        this._menu = new PanelMenu.Button(0, 'Dreams — System', false);
        const box = new St.BoxLayout({style_class:'dreams-brand'});
        box.add_child(new St.Icon({icon_name:'os-of-dreams',icon_size:20,style_class:'dreams-emblem'}));
        this._label = new St.Label({text:'Dreams',y_align:Clutter.ActorAlign.CENTER});
        box.add_child(this._label);
        this._menu.add_child(box);
        for (const [label,id] of [
            ['Files','org.gnome.Nautilus.desktop'],
            ['System Settings','org.gnome.Settings.desktop'],
            ['Applications','org.gnome.Software.desktop'],
            ['Dreams Bottles','com.usebottles.bottles.desktop']]) {
            const item = new PopupMenu.PopupMenuItem(label);
            item.connect('activate',()=>Shell.AppSystem.get_default().lookup_app(id)?.activate());
            this._menu.menu.addMenuItem(item);
        }
        this._menu.menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());
        const overview = new PopupMenu.PopupMenuItem('Show applications');
        overview.connect('activate',()=>Main.overview.showApps());
        this._menu.menu.addMenuItem(overview);
        Main.panel.addToStatusArea('dreams-brand',this._menu,0,'left');
        this._focus = global.display.connect('notify::focus-window',()=>this._updateApp());
        this._updateApp();
        // Keep the genuine clock/calendar popup and move it to the menu bar right.
        const clock=Main.panel.statusArea.dateMenu?.container;
        if(clock && Main.panel._rightBox && clock.get_parent()!==Main.panel._rightBox) {
            this._clockParent=clock.get_parent();
            this._clockIndex=this._clockParent.get_children().indexOf(clock);
            this._clock=clock;
            this._clockParent.remove_child(clock);
            Main.panel._rightBox.add_child(clock);
        }
        this._motion = new Map();
        // Observe native St.Button objects, never replace input handlers.
        // Discover refreshed app-grid and Dash-to-Dock items after relayout.
        this._overviewShowing=Main.overview.connect('showing',()=>this._attachIconMotion());
        this._animationSetting=this._desktop.connect('changed::enable-animations',()=>{
            for(const state of this._motion.values()) this._syncIcon(state,false);
        });
        this._timer=GLib.timeout_add(GLib.PRIORITY_LOW,750,()=>{
            this._attachIconMotion(); return GLib.SOURCE_CONTINUE;
        });
        this._attachIconMotion();
    }
    _updateApp(){
        const app=this._tracker?.focus_app;
        if(this._label) this._label.text=app?.get_name() || 'Dreams';
    }
    _attachIconMotion(){
        if(!this._motion) return;
        const walk=(actor)=>{
            if(!actor?.get_children) return;
            // GNOME 51 changed app-well-app to overview-tile. Show Apps
            // lives on its St.Button, with BaseIcon in the delegate.
            const candidate=actor instanceof St.Button &&
                ['overview-tile','app-well-app','show-apps'].some(c=>actor.has_style_class_name(c));
            if(candidate) {
                const visual=actor.icon?.icon || actor._delegate?.icon?.icon;
                const current=this._motion.get(actor);
                if(current && current.visual!==visual) this._unwatchIcon(current);
                if(visual && !this._motion.has(actor)) this._watchIcon(actor,visual);
            }
            for(const child of actor.get_children()) walk(child);
        };
        walk(Main.uiGroup);
        for(const state of this._motion.values()){
            if(!state.button.get_stage()) this._unwatchIcon(state);
        }
    }
    _watchIcon(button,visual){
        const state={button,visual,profile:motionProfile(button),ids:[],pressed:false,
            generation:0, original:[visual.scale_x,visual.scale_y,visual.translation_y,visual.rotation_angle_z],
            pivot:visual.get_pivot_point(), visualDestroyed:false, buttonDestroyed:false};
        this._motion.set(button,state);
        visual.set_pivot_point(.5,.5);
        state.visualId=visual.connect('destroy',()=>{
            state.visualDestroyed=true; this._unwatchIcon(state);
        });
        for(const signal of ['notify::hover','notify::pressed','notify::mapped'])
            state.ids.push(button.connect(signal,()=>this._syncIcon(state,signal==='notify::pressed')));
        state.ids.push(button.connect('destroy',()=>{
            state.buttonDestroyed=true; this._unwatchIcon(state);
        }));
        this._syncIcon(state,false);
    }
    _resetIcon(state){
        if(state.visualDestroyed) return;
        for(const property of TRANSFORM) state.visual.remove_transition(property);
        const [scale_x,scale_y,translation_y,rotation_angle_z]=state.original;
        state.visual.set({scale_x,scale_y,translation_y,rotation_angle_z});
    }
    _unwatchIcon(state){
        if(this._motion?.get(state.button)!==state) return;
        this._motion.delete(state.button);
        ++state.generation;
        if(!state.buttonDestroyed)
            for(const id of state.ids) state.button.disconnect(id);
        if(!state.visualDestroyed){
            state.visual.disconnect(state.visualId);
            this._resetIcon(state);
            state.visual.set_pivot_point(...state.pivot);
        }
    }
    _syncIcon(state,allowRebound){
        if(this._motion?.get(state.button)!==state || state.visualDestroyed) return;
        const {button,visual,profile,original}=state;
        const generation=++state.generation;
        const wasPressed=state.pressed;
        state.pressed=button.pressed;
        if(!this._desktop?.get_boolean('enable-animations') || !button.mapped){
            this._resetIcon(state); return;
        }
        const target=button.hover ? profile.hover : REST;
        const animate=(values,duration,mode,onComplete)=>{
            // Transform only the glyph actor, not the button, label, dock
            // container or urgent-app wiggle. Hitboxes and DnD stay native.
            const [sx,sy,y,angle]=values;
            visual.ease({scale_x:original[0]*sx,scale_y:original[1]*sy,
                translation_y:original[2]+y,rotation_angle_z:original[3]+angle,
                duration,mode,onComplete});
        };
        if(state.pressed){
            animate(profile.press,profile.down,Clutter.AnimationMode.EASE_OUT_CUBIC);
        } else if(allowRebound && wasPressed && button.hover) {
            animate(profile.rebound,110,Clutter.AnimationMode.EASE_OUT_CUBIC,()=>{
                if(state.generation===generation && this._motion?.get(button)===state)
                    animate(target,profile.settle,Clutter.AnimationMode.EASE_OUT_QUAD);
            });
        } else {
            animate(target,profile.up,Clutter.AnimationMode.EASE_OUT_CUBIC);
        }
    }
    disable(){
        if(this._timer){GLib.source_remove(this._timer);this._timer=0;}
        if(this._focus){global.display.disconnect(this._focus);this._focus=0;}
        if(this._overviewShowing){Main.overview.disconnect(this._overviewShowing);this._overviewShowing=0;}
        if(this._animationSetting){this._desktop.disconnect(this._animationSetting);this._animationSetting=0;}
        for(const state of this._motion?.values()||[]) this._unwatchIcon(state);
        this._motion=null;
        if(this._clock?.get_parent() && this._clockParent){
            this._clock.get_parent().remove_child(this._clock);
            this._clockParent.insert_child_at_index(this._clock,Math.max(0,this._clockIndex));
        }
        this._clock=null;this._clockParent=null;
        this._menu?.destroy();this._menu=null;this._label=null;this._tracker=null;this._desktop=null;
    }
}
