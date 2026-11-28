// Plan coordinates are metres. X points right and Z points down the drawing.
export function createNavigation({ THREE, camera, canvas, model, onModeChange, onZoomChange }) {
  const { minX, maxX, minZ, maxZ } = model.bounds;
  const centre = new THREE.Vector3((minX + maxX) / 2, model.ceilingHeight / 2, (minZ + maxZ) / 2);
  const homeTarget = centre.clone();
  const target = centre.clone();
  let homeYaw = 0.43;
  let homeElevation = 0.82;
  const orbitFov = 39;
  const walkFov = 70;
  const eyeHeight = Math.min(1.65, model.ceilingHeight - 0.1);
  const playerRadius = model.walkRadius;
  const limit = THREE.MathUtils.clamp;
  const radians = THREE.MathUtils.degToRad;
  const doc = canvas.ownerDocument;
  const win = doc.defaultView;
  const keys = new Set();
  const touchSteps = new Map();
  const pointers = new Map();
  const probe = new THREE.Vector3();
  const player = { x: model.spawn.x, z: model.spawn.z, yaw: model.spawn.yaw, pitch: 0 };
  const keysUsed = new Set(['KeyW', 'KeyS', 'KeyA', 'KeyD',
    'ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight', 'Equal', 'Minus', 'NumpadAdd', 'NumpadSubtract']);
  let mode = 'orbit';
  let spaceHeld = false;
  let orbitYaw = homeYaw;
  let elevation = homeElevation;
  let distance = 20;
  let fittedDistance = 20;
  let width = 1;
  let height = 1;
  let walkZoom = 1;
  let lastReportedZoom = -1;

  function fitDistance() {
    const portrait = width / height < 0.82;
    homeYaw = portrait ? 1.48 : 0.43;
    homeElevation = portrait ? 1.10 : 0.94;
    homeTarget.copy(centre);
    const cosYaw = Math.cos(homeYaw);
    const sinYaw = Math.sin(homeYaw);
    const cosEl = Math.cos(homeElevation);
    const sinEl = Math.sin(homeElevation);
    const tanV = Math.tan(radians(orbitFov / 2));
    const tanH = tanV * width / height;
    if (portrait && model.footprint) {
      // Fit the projected footprint so recesses do not waste space on narrow screens.
      const tanSide = 0.90 * tanH;
      let right = -Infinity;
      let left = Infinity;
      let verticalFit = 0;
      for (const [x, z] of model.footprint) {
        const dx = x - centre.x;
        const dz = z - centre.z;
        const along = sinYaw * dx + cosYaw * dz;
        const side = cosYaw * dx - sinYaw * dz;
        for (const y of [-0.22, model.ceilingHeight]) {
          const dy = y - centre.y;
          const depth = cosEl * along + sinEl * dy;
          const up = cosEl * dy - sinEl * along;
          right = Math.max(right, side + tanSide * depth);
          left = Math.min(left, side - tanSide * depth);
          verticalFit = Math.max(verticalFit, depth + Math.abs(up) / (0.80 * tanV));
        }
      }
      const sideOffset = (right + left) / 2;
      homeTarget.x += cosYaw * sideOffset;
      homeTarget.z -= sinYaw * sideOffset;
      return Math.max(verticalFit, (right - left) / (2 * tanSide));
    }
    let fit = 0;
    for (const x of [minX, maxX]) {
      for (const z of [minZ, maxZ]) {
        for (const y of [-0.22, model.ceilingHeight]) {
          const dx = x - centre.x;
          const dz = z - centre.z;
          const dy = y - centre.y;
          const along = sinYaw * dx + cosYaw * dz;
          const depth = cosEl * along + sinEl * dy;
          const side = cosYaw * dx - sinYaw * dz;
          const up = cosEl * dy - sinEl * along;
          fit = Math.max(fit, depth + Math.abs(side) / tanH, depth + Math.abs(up) / tanV);
        }
      }
    }
    return fit * 1.095;
  }

  function applyCamera() {
    if (mode === 'walk') {
      camera.position.set(player.x, eyeHeight, player.z);
      camera.rotation.set(player.pitch, player.yaw, 0, 'YXZ');
    } else {
      const horizontal = distance * Math.cos(elevation);
      camera.position.set(
        target.x + horizontal * Math.sin(orbitYaw),
        target.y + distance * Math.sin(elevation),
        target.z + horizontal * Math.cos(orbitYaw)
      );
      camera.lookAt(target);
    }
    camera.updateMatrixWorld();
  }

  function projection() {
    camera.aspect = width / height;
    camera.fov = mode === 'walk' ? 2 * Math.atan(Math.tan(radians(walkFov / 2)) / walkZoom) * 180 / Math.PI : orbitFov;
    camera.updateProjectionMatrix();
  }

  function reportZoom() {
    const zoom = mode === 'walk' ? walkZoom : fittedDistance / distance;
    if (Math.abs(zoom - lastReportedZoom) > 0.0001) {
      lastReportedZoom = zoom;
      onZoomChange?.(zoom);
    }
  }

  function resize(newWidth, newHeight) {
    if (newWidth < 1 || newHeight < 1) return;
    const scale = distance / fittedDistance;
    width = newWidth;
    height = newHeight;
    const previousYaw = homeYaw;
    const previousElevation = homeElevation;
    target.sub(homeTarget);
    fittedDistance = fitDistance();
    target.add(homeTarget);
    orbitYaw += homeYaw - previousYaw;
    elevation = limit(elevation + homeElevation - previousElevation, radians(15), radians(88.5));
    distance = limit(scale * fittedDistance, 2, fittedDistance * 4);
    projection();
    applyCamera();
    reportZoom();
  }

  function clearInput() {
    spaceHeld = false;
    keys.clear();
    touchSteps.clear();
    pointers.clear();
  }

  function setMode(next) {
    if ((next !== 'orbit' && next !== 'walk') || next === mode) return;
    mode = next;
    clearInput();
    model.setWalkMode(mode === 'walk');
    projection();
    applyCamera();
    onModeChange?.(mode);
    reportZoom();
  }

  function visit(view) {
    if (!view || !model.canStand(view.x, view.z, playerRadius)) return false;
    clearInput();
    Object.assign(player, view);
    walkZoom = 1;
    setMode('walk');
    projection();
    applyCamera();
    reportZoom();
    return true;
  }

  function reset() {
    orbitYaw = homeYaw;
    elevation = homeElevation;
    distance = fittedDistance;
    target.copy(homeTarget);
    Object.assign(player, { x: model.spawn.x, z: model.spawn.z, yaw: model.spawn.yaw, pitch: 0 });
    walkZoom = 1;
    clearInput();
    setMode('orbit');
    applyCamera();
    reportZoom();
  }

  function viewPlanePoint(clientX, clientY) {
    const rect = canvas.getBoundingClientRect();
    probe.set((clientX - rect.left) / width * 2 - 1, 1 - (clientY - rect.top) / height * 2, 0.5);
    probe.unproject(camera).sub(camera.position).normalize();
    if (probe.y > -0.025) return null;
    const t = (target.y - camera.position.y) / probe.y;
    return { x: camera.position.x + t * probe.x, z: camera.position.z + t * probe.z };
  }

  function panBetween(from, to) {
    if (!from || !to) return;
    target.x = limit(target.x + from.x - to.x, minX, maxX);
    target.z = limit(target.z + from.z - to.z, minZ, maxZ);
    applyCamera();
  }

  function zoomBy(factor, clientX, clientY) {
    if (!(factor > 0) || !Number.isFinite(factor)) return;
    if (mode === 'walk') {
      walkZoom = limit(walkZoom * factor, 0.85, 1.7);
      projection();
    } else {
      const anchored = Number.isFinite(clientX) && Number.isFinite(clientY);
      const before = anchored ? viewPlanePoint(clientX, clientY) : null;
      distance = limit(distance / factor, 2, fittedDistance * 4);
      applyCamera();
      if (before) panBetween(before, viewPlanePoint(clientX, clientY));
    }
    reportZoom();
  }

  function pointerDown(event) {
    if (event.button > 2) return;
    event.preventDefault();
    canvas.focus({ preventScroll: true });
    canvas.setPointerCapture(event.pointerId);
    pointers.set(event.pointerId, {
      x: event.clientX, y: event.clientY,
      pan: event.button === 1 || event.button === 2 || event.shiftKey
    });
  }

  function fingers() {
    const [a, b] = pointers.values();
    return {
      x: (a.x + b.x) / 2,
      y: (a.y + b.y) / 2,
      span: Math.hypot(b.x - a.x, b.y - a.y)
    };
  }

  function pointerMove(event) {
    const pointer = pointers.get(event.pointerId);
    if (!pointer) return;
    const x = event.clientX;
    const y = event.clientY;
    const dx = x - pointer.x;
    const dy = y - pointer.y;
    const multi = pointers.size > 1;
    const oldFingers = multi ? fingers() : null;
    pointer.x = x;
    pointer.y = y;
    if (multi) {
      const next = fingers();
      if (oldFingers.span > 8 && next.span > 8) {
        zoomBy(next.span / oldFingers.span, oldFingers.x, oldFingers.y);
      }
      if (mode === 'orbit') {
        panBetween(viewPlanePoint(oldFingers.x, oldFingers.y), viewPlanePoint(next.x, next.y));
      }
    } else if (mode === 'walk') {
      const sensitivity = 0.0032 / walkZoom;
      player.yaw -= dx * sensitivity;
      player.pitch = limit(player.pitch - dy * sensitivity, -1.32, 1.32);
      applyCamera();
    } else if (pointer.pan || event.shiftKey || (spaceHeld && event.pointerType !== 'touch')) {
      panBetween(viewPlanePoint(x - dx, y - dy), viewPlanePoint(x, y));
    } else {
      orbitYaw -= dx * 0.007;
      elevation = limit(elevation + dy * 0.006, radians(15), radians(88.5));
      applyCamera();
    }
  }

  function wheel(event) {
    event.preventDefault();
    const unit = event.deltaMode === 1 ? 16 : event.deltaMode === 2 ? height : 1;
    zoomBy(Math.exp(-limit(event.deltaY * unit, -280, 280) * 0.0017), event.clientX, event.clientY);
  }

  function keyDown(event) {
    if (event.ctrlKey || event.metaKey || event.altKey || event.defaultPrevented) return;
    if (doc.querySelector('dialog[open]')) return;
    if (event.code === 'Escape' && mode === 'walk') {
      event.preventDefault();
      setMode('orbit');
      return;
    }
    if (event.target?.matches?.('select, textarea, input, [contenteditable="true"]')) return;
    if (event.code === 'Space' && mode === 'orbit') {
      spaceHeld = true;
      // Suppress page scrolling on the viewer; toolbar controls keep native Space activation.
      if (event.target === canvas || event.target === doc.body || event.target === doc.documentElement) {
        event.preventDefault();
      }
      return;
    }
    if (!keysUsed.has(event.code)) return;
    if (mode === 'orbit' && ['KeyW', 'KeyS', 'KeyA', 'KeyD'].includes(event.code)) return;
    event.preventDefault();
    keys.add(event.code);
  }

  function movePlayer(forward, right, travel) {
    const magnitude = Math.hypot(forward, right);
    if (!magnitude || !travel) return;
    const cosine = Math.cos(player.yaw);
    const sine = Math.sin(player.yaw);
    const dx = (right * cosine - forward * sine) / magnitude * travel;
    const dz = (-right * sine - forward * cosine) / magnitude * travel;
    // Small steps still collide with narrow partitions on slow frames. Separating
    // the axes allows a person to slide along a wall and into an adjacent doorway.
    const slices = Math.ceil(travel / 0.055);
    for (let i = 0; i < slices; i++) {
      const x = player.x + dx / slices;
      const z = player.z + dz / slices;
      if (model.canStand(x, player.z, playerRadius)) player.x = x;
      if (model.canStand(player.x, z, playerRadius)) player.z = z;
    }
  }

  function update(deltaSeconds) {
    const dt = limit(deltaSeconds || 0, 0, 0.1);
    if (!keys.size && !touchSteps.size) return;
    const plus = keys.has('Equal') || keys.has('NumpadAdd');
    const minus = keys.has('Minus') || keys.has('NumpadSubtract');
    if (plus !== minus) zoomBy(Math.exp((plus ? 1 : -1) * dt * 1.5));
    const horizontal = Number(keys.has('ArrowRight')) - Number(keys.has('ArrowLeft'));
    const vertical = Number(keys.has('ArrowUp')) - Number(keys.has('ArrowDown'));
    if (mode === 'walk') {
      player.yaw -= horizontal * dt * 1.65;
      const pad = new Set(touchSteps.values());
      const forward = limit(vertical + Number(keys.has('KeyW') || pad.has('forward')) - Number(keys.has('KeyS') || pad.has('back')), -1, 1);
      const right = Number(keys.has('KeyD') || pad.has('right')) - Number(keys.has('KeyA') || pad.has('left'));
      movePlayer(forward, right, dt * 1.7);
    } else {
      orbitYaw += horizontal * dt * 1.15;
      elevation = limit(elevation + vertical * dt * 0.85, radians(15), radians(88.5));
    }
    applyCamera();
  }

  canvas.style.touchAction = 'none';
  if (!canvas.hasAttribute('tabindex')) canvas.tabIndex = 0;
  canvas.addEventListener('contextmenu', event => event.preventDefault());
  canvas.addEventListener('pointerdown', pointerDown);
  canvas.addEventListener('pointermove', pointerMove);
  for (const type of ['pointerup', 'pointercancel', 'lostpointercapture']) {
    canvas.addEventListener(type, event => pointers.delete(event.pointerId));
    doc.addEventListener(type, event => touchSteps.delete(event.pointerId));
  }
  canvas.addEventListener('wheel', wheel, { passive: false });
  doc.addEventListener('pointerdown', event => {
    const button = event.target.closest?.('[data-move]');
    if (mode !== 'walk' || !button) return;
    event.preventDefault();
    button.setPointerCapture(event.pointerId);
    touchSteps.set(event.pointerId, button.dataset.move);
  });
  win.addEventListener('keydown', keyDown);
  win.addEventListener('keyup', event => {
    if (event.code === 'Space') spaceHeld = false;
    keys.delete(event.code);
  });
  win.addEventListener('blur', clearInput);
  doc.addEventListener('visibilitychange', () => { if (doc.hidden) clearInput(); });

  model.setWalkMode(false);
  const rect = canvas.getBoundingClientRect();
  resize(Math.max(rect.width, 1), Math.max(rect.height, 1));
  return { setMode, visit, zoomBy, reset, update, resize, get mode() { return mode; } };
}
