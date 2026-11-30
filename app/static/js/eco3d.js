/**
 * EcoTrack 3D WebGL Engine (Three.js)
 * Interactive 3D Eco-Globe, orbiting recycling rings, smart collection nodes, and particle field.
 */
(function (global) {
  'use strict';

  function initHeroScene(containerId) {
    const container = document.getElementById(containerId);
    if (!container || typeof global.THREE === 'undefined') return;
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;

    const THREE = global.THREE;
    const width = container.clientWidth || 520;
    const height = container.clientHeight || 460;

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(42, width / height, 0.1, 100);
    camera.position.set(0, 0.2, 6.4);

    const renderer = new THREE.WebGLRenderer({ alpha: true, antialias: true, powerPreference: 'high-performance' });
    renderer.setSize(width, height);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.setClearColor(0x000000, 0);
    container.innerHTML = '';
    container.appendChild(renderer.domElement);

    // Lighting
    const ambient = new THREE.AmbientLight(0xd1fae5, 1.1);
    scene.add(ambient);

    const dirLight1 = new THREE.DirectionalLight(0x34d399, 2.2);
    dirLight1.position.set(5, 6, 5);
    scene.add(dirLight1);

    const dirLight2 = new THREE.DirectionalLight(0x84cc16, 1.4);
    dirLight2.position.set(-5, -4, 3);
    scene.add(dirLight2);

    const pointLight = new THREE.PointLight(0x10b981, 2.5, 14);
    pointLight.position.set(2, 2, 4);
    scene.add(pointLight);

    // Main 3D Group
    const world = new THREE.Group();
    scene.add(world);

    // 1. Low-poly Eco Core Globe
    const coreGeo = new THREE.IcosahedronGeometry(1.62, 2);
    const coreMat = new THREE.MeshStandardMaterial({
      color: 0x059669,
      roughness: 0.35,
      metalness: 0.25,
      flatShading: true,
    });
    const coreMesh = new THREE.Mesh(coreGeo, coreMat);
    world.add(coreMesh);

    // 2. Glowing Wireframe Geodesic Shell
    const wireGeo = new THREE.IcosahedronGeometry(1.74, 2);
    const wireMat = new THREE.MeshBasicMaterial({
      color: 0x34d399,
      wireframe: true,
      transparent: true,
      opacity: 0.38,
    });
    const wireMesh = new THREE.Mesh(wireGeo, wireMat);
    world.add(wireMesh);

    // 3. Orbiting 3D Recycling Rings
    const ringConfigs = [
      { radius: 2.35, tube: 0.032, color: 0x6ee7b7, rx: 1.15, ry: 0.35, rz: 0.1 },
      { radius: 2.65, tube: 0.022, color: 0xa3e635, rx: -0.85, ry: 0.65, rz: -0.2 },
      { radius: 2.15, tube: 0.018, color: 0x38bdf8, rx: 0.45, ry: -1.1, rz: 0.5 },
    ];
    const rings = [];
    ringConfigs.forEach((cfg) => {
      const rGeo = new THREE.TorusGeometry(cfg.radius, cfg.tube, 16, 96);
      const rMat = new THREE.MeshStandardMaterial({
        color: cfg.color,
        emissive: cfg.color,
        emissiveIntensity: 0.35,
        roughness: 0.25,
        metalness: 0.6,
        transparent: true,
        opacity: 0.85,
      });
      const ring = new THREE.Mesh(rGeo, rMat);
      ring.rotation.set(cfg.rx, cfg.ry, cfg.rz);
      world.add(ring);
      rings.push(ring);
    });

    // 4. Smart Collection Nodes orbiting the rings
    const nodes = [];
    const nodeGeo = new THREE.OctahedronGeometry(0.11, 0);
    const nodeColors = [0x34d399, 0xa3e635, 0xfbbf24, 0x38bdf8, 0x10b981, 0x4ade80];
    for (let i = 0; i < 8; i++) {
      const nMat = new THREE.MeshStandardMaterial({
        color: nodeColors[i % nodeColors.length],
        emissive: nodeColors[i % nodeColors.length],
        emissiveIntensity: 0.6,
        roughness: 0.2,
      });
      const node = new THREE.Mesh(nodeGeo, nMat);
      const angle = (i / 8) * Math.PI * 2;
      const orbitRadius = 2.2 + (i % 3) * 0.28;
      node.userData = {
        angle,
        radius: orbitRadius,
        speed: 0.004 + (i % 3) * 0.002,
        yOffset: Math.sin(i * 1.4) * 0.75,
        tilt: (i % 2 === 0 ? 1 : -1) * 0.35,
      };
      world.add(node);
      nodes.push(node);
    }

    // 5. Floating 3D Particle Field
    const particleCount = 180;
    const pGeo = new THREE.BufferGeometry();
    const positions = new Float32Array(particleCount * 3);
    for (let i = 0; i < particleCount; i++) {
      positions[i * 3] = (Math.random() - 0.5) * 9.5;
      positions[i * 3 + 1] = (Math.random() - 0.5) * 7.5;
      positions[i * 3 + 2] = (Math.random() - 0.5) * 6.0;
    }
    pGeo.setAttribute('position', new THREE.BufferAttribute(positions, 3));
    const pMat = new THREE.PointsMaterial({
      color: 0x6ee7b7,
      size: 0.055,
      transparent: true,
      opacity: 0.7,
    });
    const particles = new THREE.Points(pGeo, pMat);
    scene.add(particles);

    // Interactive Mouse Parallax & Drag
    let targetRx = 0.15;
    let targetRy = 0;
    let isDragging = false;
    let prevX = 0;
    let prevY = 0;

    container.addEventListener('pointerdown', (e) => {
      isDragging = true;
      prevX = e.clientX;
      prevY = e.clientY;
    });
    window.addEventListener('pointerup', () => { isDragging = false; });
    window.addEventListener('pointermove', (e) => {
      if (isDragging) {
        const dx = e.clientX - prevX;
        const dy = e.clientY - prevY;
        targetRy += dx * 0.008;
        targetRx += dy * 0.006;
        prevX = e.clientX;
        prevY = e.clientY;
      } else {
        const nx = (e.clientX / window.innerWidth - 0.5) * 2;
        const ny = (e.clientY / window.innerHeight - 0.5) * 2;
        targetRy = nx * 0.45;
        targetRx = ny * 0.25 + 0.12;
      }
    });

    // Resize handling
    function onResize() {
      const w = container.clientWidth || 520;
      const h = container.clientHeight || 460;
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
      renderer.setSize(w, h);
    }
    window.addEventListener('resize', onResize);

    // Animation loop
    let frameId;
    const clock = new THREE.Clock();
    function animate() {
      frameId = requestAnimationFrame(animate);
      const t = clock.getElapsedTime();

      coreMesh.rotation.y += 0.0035;
      coreMesh.rotation.x = Math.sin(t * 0.4) * 0.08;
      wireMesh.rotation.y -= 0.0022;
      wireMesh.rotation.z += 0.0012;

      rings[0].rotation.z += 0.004;
      rings[1].rotation.x += 0.003;
      rings[2].rotation.y -= 0.005;

      nodes.forEach((n) => {
        n.userData.angle += n.userData.speed;
        const a = n.userData.angle;
        const r = n.userData.radius;
        n.position.set(
          Math.cos(a) * r,
          Math.sin(a * 1.2) * n.userData.yOffset + Math.sin(t + a) * 0.12,
          Math.sin(a) * r
        );
        n.rotation.x += 0.02;
        n.rotation.y += 0.025;
      });

      particles.rotation.y = t * 0.03;
      world.rotation.x += (targetRx - world.rotation.x) * 0.05;
      world.rotation.y += (targetRy - world.rotation.y) * 0.05;
      world.position.y = Math.sin(t * 1.2) * 0.08;

      renderer.render(scene, camera);
    }
    animate();

    return () => {
      cancelAnimationFrame(frameId);
      window.removeEventListener('resize', onResize);
      renderer.dispose();
    };
  }

  function initAuthScene(containerId) {
    const container = document.getElementById(containerId);
    if (!container || typeof global.THREE === 'undefined') return;
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;

    const THREE = global.THREE;
    const width = container.clientWidth || 500;
    const height = container.clientHeight || 600;

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(45, width / height, 0.1, 100);
    camera.position.set(0, 0, 5.5);

    const renderer = new THREE.WebGLRenderer({ alpha: true, antialias: true });
    renderer.setSize(width, height);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.setClearColor(0x000000, 0);
    container.appendChild(renderer.domElement);

    const ambient = new THREE.AmbientLight(0xffffff, 0.9);
    scene.add(ambient);
    const light = new THREE.DirectionalLight(0x6ee7b7, 2.0);
    light.position.set(3, 4, 5);
    scene.add(light);

    const knotGeo = new THREE.TorusKnotGeometry(1.15, 0.34, 110, 18);
    const knotMat = new THREE.MeshStandardMaterial({
      color: 0x10b981,
      emissive: 0x064e3b,
      roughness: 0.25,
      metalness: 0.55,
      wireframe: true,
      transparent: true,
      opacity: 0.32,
    });
    const knot = new THREE.Mesh(knotGeo, knotMat);
    scene.add(knot);

    const pGeo = new THREE.BufferGeometry();
    const pPos = new Float32Array(120 * 3);
    for (let i = 0; i < 120; i++) {
      pPos[i * 3] = (Math.random() - 0.5) * 8;
      pPos[i * 3 + 1] = (Math.random() - 0.5) * 8;
      pPos[i * 3 + 2] = (Math.random() - 0.5) * 5;
    }
    pGeo.setAttribute('position', new THREE.BufferAttribute(pPos, 3));
    const pMat = new THREE.PointsMaterial({ color: 0xa7f3d0, size: 0.05, transparent: true, opacity: 0.65 });
    const pts = new THREE.Points(pGeo, pMat);
    scene.add(pts);

    function animate() {
      requestAnimationFrame(animate);
      knot.rotation.x += 0.003;
      knot.rotation.y += 0.005;
      pts.rotation.y -= 0.0015;
      renderer.render(scene, camera);
    }
    animate();

    window.addEventListener('resize', () => {
      const w = container.clientWidth || 500;
      const h = container.clientHeight || 600;
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
      renderer.setSize(w, h);
    });
  }

  global.EcoTrack3D = {
    initHeroScene,
    initAuthScene,
  };
})(window);
