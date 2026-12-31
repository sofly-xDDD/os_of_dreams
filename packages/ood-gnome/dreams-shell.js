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
        this._hovered = new Map();
        // Observe Dash to Dock's own live application actors; the extension
        // remains responsible for activation, running indicators and geometry.
        this._timer=GLib.timeout_add_seconds(GLib.PRIORITY_LOW,2,()=>{
            this._attachDockHover(); return GLib.SOURCE_CONTINUE;
        });
        this._attachDockHover();
    }
    _updateApp(){
        const app=this._tracker?.focus_app;
        if(this._label) this._label.text=app?.get_name() || 'Dreams';
    }
    _attachDockHover(){
        if(!this._hovered) return;
        for(const [actor,ids] of this._hovered){
            if(!actor.get_stage()) {
                for(const id of ids) try{actor.disconnect(id);}catch(_){}
                this._hovered.delete(actor);
            }
        }
        const walk=(actor,within=false)=>{
            if(!actor?.get_children) return;
            let name=actor.get_name?.() || actor.name || '';
            within=within || name==='dashtodockContainer';
            if(within && actor.has_style_class_name?.('show-apps') && !this._hovered.has(actor)) this._watchIcon(actor);
            if(within && actor.has_style_class_name?.('app-well-app') && !this._hovered.has(actor)) this._watchIcon(actor);
            for(const child of actor.get_children()) walk(child,within);
        };
        walk(Main.uiGroup);
    }
    _watchIcon(actor){
        const scale=(value)=>{
            if(!this._desktop?.get_boolean('enable-animations')) value=1;
            actor.set_pivot_point(.5,1);
            actor.ease({scale_x:value,scale_y:value,duration:160,mode:Clutter.AnimationMode.EASE_OUT_QUAD});
        };
        this._hovered.set(actor,[
            actor.connect('enter-event',()=>{scale(1.13);return Clutter.EVENT_PROPAGATE;}),
            actor.connect('leave-event',()=>{scale(1);return Clutter.EVENT_PROPAGATE;}),
        ]);
    }
    disable(){
        if(this._timer){GLib.source_remove(this._timer);this._timer=0;}
        if(this._focus){global.display.disconnect(this._focus);this._focus=0;}
        for(const [actor,ids] of this._hovered||[]){
            for(const id of ids){try{actor.disconnect(id);}catch(_){}}
            try{actor.remove_all_transitions();actor.scale_x=1;actor.scale_y=1;}catch(_){}
        }
        this._hovered=null;
        if(this._clock?.get_parent() && this._clockParent){
            this._clock.get_parent().remove_child(this._clock);
            this._clockParent.insert_child_at_index(this._clock,Math.max(0,this._clockIndex));
        }
        this._clock=null;this._clockParent=null;
        this._menu?.destroy();this._menu=null;this._label=null;this._tracker=null;this._desktop=null;
    }
}
