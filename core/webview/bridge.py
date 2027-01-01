import json

from PySide6.QtCore import QMetaMethod


def _jsonable(value):
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, (list, tuple)):
        return [_jsonable(item) for item in value]
    if isinstance(value, dict):
        return {str(key): _jsonable(item) for key, item in value.items()}
    return None


def build_shim_script(definitions):
    script = """
(function() {
  if (!window.qt) { window.qt = {}; }
  if (!window.qt.webChannelTransport) { window.qt.webChannelTransport = {__ccShim: true}; }
  if (window.__ccWebBridgeInstalled) { return; }
  window.__ccWebBridgeInstalled = true;
  var callbacks = {};
  window.__ccBridgeEmit = function(objectName, signalName, args) {
    var key = objectName + '.' + signalName;
    var list = callbacks[key] || [];
    for (var i = 0; i < list.length; i++) {
      try { list[i].apply(null, args || []); } catch (err) { console.error(err); }
    }
  };
  function makeSignal(objectName, signalName) {
    return {
      connect: function(cb) {
        if (typeof cb !== 'function') { return; }
        var key = objectName + '.' + signalName;
        if (!callbacks[key]) { callbacks[key] = []; }
        callbacks[key].push(cb);
      },
      disconnect: function(cb) {
        var key = objectName + '.' + signalName;
        var list = callbacks[key] || [];
        var index = list.indexOf(cb);
        if (index >= 0) { list.splice(index, 1); }
      }
    };
  }
  function makeProxy(objectName, def) {
    var proxy = {};
    var methods = def.methods || [];
    var signalNames = def.signals || [];
    for (var i = 0; i < methods.length; i++) {
      (function(methodName) {
        proxy[methodName] = function() {
          var args = Array.prototype.slice.call(arguments);
          var cb = null;
          if (args.length && typeof args[args.length - 1] === 'function') {
            cb = args.pop();
          }
          var promise = window.qtwebview.api[methodName].apply(null, args);
          if (cb) {
            promise.then(function(result) {
              try { cb(result === undefined ? null : result); } catch (err) { console.error(err); }
            }, function(err) {
              console.error('bridge call failed: ' + methodName + ' ' + err);
            });
          } else if (promise && typeof promise.catch === 'function') {
            promise.catch(function(err) {
              console.error('bridge call failed: ' + methodName + ' ' + err);
            });
          }
          return promise;
        };
      })(methods[i]);
    }
    for (var j = 0; j < signalNames.length; j++) {
      proxy[signalNames[j]] = makeSignal(objectName, signalNames[j]);
    }
    return proxy;
  }
  var objects = {};
  var definitions = __DEFINITIONS__;
  for (var objectName in definitions) {
    if (Object.prototype.hasOwnProperty.call(definitions, objectName)) {
      objects[objectName] = makeProxy(objectName, definitions[objectName]);
    }
  }
  window.QWebChannel = function(transport, callback) {
    if (typeof callback === 'function') {
      setTimeout(function() { callback({ objects: objects }); }, 0);
    }
  };
})();
"""
    return script.replace("__DEFINITIONS__", json.dumps(definitions, ensure_ascii=False))


class BridgeBinding:
    def __init__(self, view, name, obj, signals=()):
        self.view = view
        self.name = name
        self.obj = obj
        self.signals = tuple(signals or ())
        self.methods = []
        self._handlers = []
        self._bound = False

    def collect_api(self):
        api = {}
        meta = self.obj.metaObject()
        offset = meta.methodOffset()
        for index in range(offset, meta.methodCount()):
            method = meta.method(index)
            if method.methodType() != QMetaMethod.MethodType.Slot:
                continue
            if method.access() != QMetaMethod.Access.Public:
                continue
            name = bytes(method.name()).decode()
            if not name or name.startswith("_") or name in api:
                continue
            self.methods.append(name)
            api[name] = self._make_caller(name)
        return api

    def _make_caller(self, name):
        obj = self.obj

        def call(*args):
            return _jsonable(getattr(obj, name)(*args))

        return call

    def bind_signals(self):
        if self._bound:
            return
        self._bound = True
        for name in self.signals:
            signal = getattr(self.obj, name, None)
            if signal is None:
                continue

            def handler(*args, _signal=name, _view=self.view, _object=self.name):
                _view.emit_bridge_signal(_object, _signal, list(args))

            try:
                signal.connect(handler)
            except Exception:
                continue
            self._handlers.append(handler)
