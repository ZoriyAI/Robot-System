(() => {
  // ../../../home/aap/WorkSpace/Codex/Robot-System/presentation/node_modules/motion-utils/dist/es/format-error-message.mjs
  function formatErrorMessage(message, errorCode) {
    return errorCode ? `${message}. For more information and steps for solving, visit https://motion.dev/troubleshooting/${errorCode}` : message;
  }

  // ../../../home/aap/WorkSpace/Codex/Robot-System/presentation/node_modules/motion-utils/dist/es/errors.mjs
  var warning = () => {
  };
  var invariant = () => {
  };
  if (typeof process !== "undefined" && true) {
    warning = (check, message, errorCode) => {
      if (!check && typeof console !== "undefined") {
        console.warn(formatErrorMessage(message, errorCode));
      }
    };
    invariant = (check, message, errorCode) => {
      if (!check) {
        throw new Error(formatErrorMessage(message, errorCode));
      }
    };
  }

  // ../../../home/aap/WorkSpace/Codex/Robot-System/presentation/node_modules/motion-utils/dist/es/global-config.mjs
  var MotionGlobalConfig = {};

  // ../../../home/aap/WorkSpace/Codex/Robot-System/presentation/node_modules/motion-utils/dist/es/memo.mjs
  // @__NO_SIDE_EFFECTS__
  function memo(callback) {
    let result;
    return () => {
      if (result === void 0)
        result = callback();
      return result;
    };
  }

  // ../../../home/aap/WorkSpace/Codex/Robot-System/presentation/node_modules/motion-utils/dist/es/noop.mjs
  var noop = /* @__NO_SIDE_EFFECTS__ */ (any) => any;

  // ../../../home/aap/WorkSpace/Codex/Robot-System/presentation/node_modules/motion-utils/dist/es/time-conversion.mjs
  var secondsToMilliseconds = /* @__NO_SIDE_EFFECTS__ */ (seconds) => seconds * 1e3;
  var millisecondsToSeconds = /* @__NO_SIDE_EFFECTS__ */ (milliseconds) => milliseconds / 1e3;

  // ../../../home/aap/WorkSpace/Codex/Robot-System/presentation/node_modules/motion-utils/dist/es/easing/utils/is-bezier-definition.mjs
  var isBezierDefinition = /* @__NO_SIDE_EFFECTS__ */ (easing) => Array.isArray(easing) && typeof easing[0] === "number";

  // ../../../home/aap/WorkSpace/Codex/Robot-System/presentation/node_modules/motion-dom/dist/es/frameloop/frame-data.mjs
  var frameData = {
    delta: 0,
    timestamp: 0,
    isProcessing: false
  };

  // ../../../home/aap/WorkSpace/Codex/Robot-System/presentation/node_modules/motion-dom/dist/es/frameloop/sync-time.mjs
  var now;
  function clearTime() {
    now = void 0;
  }
  var time = {
    now: () => {
      if (now === void 0) {
        time.set(frameData.isProcessing || MotionGlobalConfig.useManualTiming ? frameData.timestamp : performance.now());
      }
      return now;
    },
    set: (newTime) => {
      now = newTime;
      queueMicrotask(clearTime);
    }
  };

  // ../../../home/aap/WorkSpace/Codex/Robot-System/presentation/node_modules/motion-dom/dist/es/animation/waapi/utils/linear.mjs
  var generateLinearEasing = (easing, duration, resolution = 10) => {
    let points = "";
    const numPoints = Math.max(Math.round(duration / resolution), 2);
    for (let i = 0; i < numPoints; i++) {
      points += Math.round(easing(i / (numPoints - 1)) * 1e4) / 1e4 + ", ";
    }
    return `linear(${points.substring(0, points.length - 2)})`;
  };

  // ../../../home/aap/WorkSpace/Codex/Robot-System/presentation/node_modules/motion-dom/dist/es/animation/keyframes/get-final.mjs
  var isNotNull = (value) => value !== null;
  function getFinalKeyframe(keyframes, { repeat, repeatType = "loop" }, finalKeyframe, speed = 1) {
    const resolvedKeyframes = keyframes.filter(isNotNull);
    const useFirstKeyframe = speed < 0 || repeat && repeatType !== "loop" && repeat % 2 === 1;
    const index = useFirstKeyframe ? 0 : resolvedKeyframes.length - 1;
    return !index || finalKeyframe === void 0 ? resolvedKeyframes[index] : finalKeyframe;
  }

  // ../../../home/aap/WorkSpace/Codex/Robot-System/presentation/node_modules/motion-dom/dist/es/animation/utils/notify-inspector.mjs
  function baseRecord(kind, animation) {
    return {
      kind,
      animation,
      timestamp: time.now(),
      frameTimestamp: frameData.timestamp,
      frameIsProcessing: frameData.isProcessing
    };
  }
  function notifyAnimationStart(animation, options, transition) {
    const notify = globalThis.__MOTION_INSPECT__;
    if (!notify)
      return;
    try {
      notify({
        ...baseRecord("animation-start", animation),
        options: transition ? { ...options, ...transition } : options
      });
    } catch {
    }
  }

  // ../../../home/aap/WorkSpace/Codex/Robot-System/presentation/node_modules/motion-dom/dist/es/animation/utils/WithPromise.mjs
  var WithPromise = class {
    constructor() {
      this.isResolved = false;
    }
    get finished() {
      if (!this._finished) {
        this._finished = this.isResolved ? Promise.resolve() : new Promise((resolve) => {
          this._resolve = resolve;
        });
      }
      return this._finished;
    }
    updateFinished() {
      this._finished = this._resolve = void 0;
      this.isResolved = false;
    }
    notifyFinished() {
      this.isResolved = true;
      this._resolve?.();
    }
    /**
     * Allows the animation to be awaited.
     *
     * @deprecated Use `finished` instead.
     */
    then(onResolve, onReject) {
      return this.finished.then(onResolve, onReject);
    }
  };

  // ../../../home/aap/WorkSpace/Codex/Robot-System/presentation/node_modules/motion-dom/dist/es/animation/keyframes/utils/fill-wildcards.mjs
  function fillWildcards(keyframes) {
    for (let i = 1; i < keyframes.length; i++) {
      keyframes[i] ?? (keyframes[i] = keyframes[i - 1]);
    }
  }

  // ../../../home/aap/WorkSpace/Codex/Robot-System/presentation/node_modules/motion-dom/dist/es/render/dom/is-css-var.mjs
  var isCSSVar = (name) => name.startsWith("--");

  // ../../../home/aap/WorkSpace/Codex/Robot-System/presentation/node_modules/motion-dom/dist/es/render/dom/style-set.mjs
  function setStyle(element, name, value) {
    isCSSVar(name) ? element.style.setProperty(name, value) : element.style[name] = value;
  }

  // ../../../home/aap/WorkSpace/Codex/Robot-System/presentation/node_modules/motion-dom/dist/es/utils/supports/flags.mjs
  var supportsFlags = {};

  // ../../../home/aap/WorkSpace/Codex/Robot-System/presentation/node_modules/motion-dom/dist/es/utils/supports/memo.mjs
  function memoSupports(callback, supportsFlag) {
    const memoized = memo(callback);
    return () => supportsFlags[supportsFlag] ?? memoized();
  }

  // ../../../home/aap/WorkSpace/Codex/Robot-System/presentation/node_modules/motion-dom/dist/es/utils/supports/scroll-timeline.mjs
  var supportsScrollTimeline = /* @__PURE__ */ memoSupports(() => window.ScrollTimeline !== void 0, "scrollTimeline");

  // ../../../home/aap/WorkSpace/Codex/Robot-System/presentation/node_modules/motion-dom/dist/es/utils/supports/linear-easing.mjs
  var supportsLinearEasing = /* @__PURE__ */ memoSupports(() => {
    try {
      document.createElement("div").animate({ opacity: 0 }, { easing: "linear(0, 1)" });
    } catch (e) {
      return false;
    }
    return true;
  }, "linearEasing");

  // ../../../home/aap/WorkSpace/Codex/Robot-System/presentation/node_modules/motion-dom/dist/es/animation/waapi/easing/cubic-bezier.mjs
  var cubicBezierAsString = ([a, b, c, d]) => `cubic-bezier(${a}, ${b}, ${c}, ${d})`;

  // ../../../home/aap/WorkSpace/Codex/Robot-System/presentation/node_modules/motion-dom/dist/es/animation/waapi/easing/supported.mjs
  var supportedWaapiEasing = {
    linear: "linear",
    ease: "ease",
    easeIn: "ease-in",
    easeOut: "ease-out",
    easeInOut: "ease-in-out",
    circIn: /* @__PURE__ */ cubicBezierAsString([0, 0.65, 0.55, 1]),
    circOut: /* @__PURE__ */ cubicBezierAsString([0.55, 0, 1, 0.45]),
    backIn: /* @__PURE__ */ cubicBezierAsString([0.31, 0.01, 0.66, -0.59]),
    backOut: /* @__PURE__ */ cubicBezierAsString([0.33, 1.53, 0.69, 0.99])
  };

  // ../../../home/aap/WorkSpace/Codex/Robot-System/presentation/node_modules/motion-dom/dist/es/animation/waapi/easing/map-easing.mjs
  function mapEasingToNativeEasing(easing, duration) {
    if (!easing) {
      return void 0;
    } else if (typeof easing === "function") {
      return supportsLinearEasing() ? generateLinearEasing(easing, duration) : "ease-out";
    } else if (isBezierDefinition(easing)) {
      return cubicBezierAsString(easing);
    } else if (Array.isArray(easing)) {
      return easing.map((segmentEasing) => mapEasingToNativeEasing(segmentEasing, duration) || supportedWaapiEasing.easeOut);
    } else {
      return supportedWaapiEasing[easing];
    }
  }

  // ../../../home/aap/WorkSpace/Codex/Robot-System/presentation/node_modules/motion-dom/dist/es/animation/waapi/start-waapi-animation.mjs
  function startWaapiAnimation(element, valueName, keyframes, { delay = 0, duration = 300, repeat = 0, repeatType = "loop", ease = "easeOut", times } = {}, pseudoElement = void 0) {
    const keyframeOptions = {
      [valueName]: keyframes
    };
    if (times)
      keyframeOptions.offset = times;
    const easing = mapEasingToNativeEasing(ease, duration);
    if (Array.isArray(easing))
      keyframeOptions.easing = easing;
    const options = {
      delay,
      duration,
      easing: !Array.isArray(easing) ? easing : "linear",
      fill: "both",
      iterations: repeat + 1,
      direction: repeatType === "reverse" ? "alternate" : "normal"
    };
    if (pseudoElement)
      options.pseudoElement = pseudoElement;
    return element.animate(keyframeOptions, options);
  }

  // ../../../home/aap/WorkSpace/Codex/Robot-System/presentation/node_modules/motion-dom/dist/es/animation/generators/utils/is-generator.mjs
  function isGenerator(type) {
    return typeof type === "function" && "applyToOptions" in type;
  }

  // ../../../home/aap/WorkSpace/Codex/Robot-System/presentation/node_modules/motion-dom/dist/es/animation/waapi/utils/apply-generator.mjs
  function applyGeneratorOptions({ type, ...options }) {
    if (isGenerator(type) && supportsLinearEasing()) {
      return type.applyToOptions(options);
    } else {
      options.duration ?? (options.duration = 300);
      options.ease ?? (options.ease = "easeOut");
    }
    return options;
  }

  // ../../../home/aap/WorkSpace/Codex/Robot-System/presentation/node_modules/motion-dom/dist/es/animation/NativeAnimation.mjs
  var NativeAnimation = class extends WithPromise {
    constructor(options) {
      super();
      this.finishedTime = null;
      this.isStopped = false;
      this.manualStartTime = null;
      if (!options)
        return;
      const { element, name, keyframes, pseudoElement, allowFlatten = false, finalKeyframe, onComplete } = options;
      this.isPseudoElement = Boolean(pseudoElement);
      this.allowFlatten = allowFlatten;
      this.options = options;
      invariant(typeof options.type !== "string", `Mini animate() doesn't support "type" as a string.`, "mini-spring");
      const transition = applyGeneratorOptions(options);
      this.animation = startWaapiAnimation(element, name, keyframes, transition, pseudoElement);
      if (transition.autoplay === false) {
        this.animation.pause();
      }
      this.animation.onfinish = () => {
        this.finishedTime = this.time;
        if (!pseudoElement) {
          const keyframe = getFinalKeyframe(keyframes, this.options, finalKeyframe, this.speed);
          if (this.updateMotionValue) {
            this.updateMotionValue(keyframe);
          }
          setStyle(element, name, keyframe);
          this.animation.cancel();
        }
        onComplete?.();
        this.notifyFinished();
      };
      notifyAnimationStart(this, options, transition);
    }
    play() {
      if (this.isStopped)
        return;
      this.manualStartTime = null;
      this.animation.play();
      if (this.state === "finished") {
        this.updateFinished();
      }
    }
    pause() {
      this.animation.pause();
    }
    complete() {
      this.animation.finish?.();
    }
    cancel() {
      try {
        this.animation.cancel();
      } catch (e) {
      }
    }
    stop() {
      if (this.isStopped)
        return;
      this.isStopped = true;
      const { state } = this;
      if (state === "idle" || state === "finished") {
        return;
      }
      if (this.updateMotionValue) {
        this.updateMotionValue();
      } else {
        this.commitStyles();
      }
      if (!this.isPseudoElement)
        this.cancel();
    }
    /**
     * WAAPI doesn't natively have any interruption capabilities.
     *
     * In this method, we commit styles back to the DOM before cancelling
     * the animation.
     *
     * This is designed to be overridden by NativeAnimationExtended, which
     * will create a renderless JS animation and sample it twice to calculate
     * its current value, "previous" value, and therefore allow
     * Motion to also correctly calculate velocity for any subsequent animation
     * while deferring the commit until the next animation frame.
     */
    commitStyles() {
      const element = this.options?.element;
      if (!this.isPseudoElement && element?.isConnected) {
        this.animation.commitStyles?.();
      }
    }
    get duration() {
      const duration = this.animation.effect?.getComputedTiming?.().duration || 0;
      return millisecondsToSeconds(Number(duration));
    }
    get iterationDuration() {
      const { delay = 0 } = this.options || {};
      return this.duration + millisecondsToSeconds(delay);
    }
    get time() {
      return millisecondsToSeconds(Number(this.animation.currentTime) || 0);
    }
    set time(newTime) {
      const wasFinished = this.finishedTime !== null;
      this.manualStartTime = null;
      this.finishedTime = null;
      this.animation.currentTime = secondsToMilliseconds(newTime);
      if (wasFinished) {
        this.animation.pause();
      }
    }
    /**
     * The playback speed of the animation.
     * 1 = normal speed, 2 = double speed, 0.5 = half speed.
     */
    get speed() {
      return this.animation.playbackRate;
    }
    set speed(newSpeed) {
      if (newSpeed < 0)
        this.finishedTime = null;
      this.animation.playbackRate = newSpeed;
    }
    get state() {
      return this.finishedTime !== null ? "finished" : this.animation.playState;
    }
    get startTime() {
      return this.manualStartTime ?? Number(this.animation.startTime);
    }
    set startTime(newStartTime) {
      this.manualStartTime = this.animation.startTime = newStartTime;
    }
    /**
     * Attaches a timeline to the animation, for instance the `ScrollTimeline`.
     */
    attachTimeline({
      timeline,
      onAttach,
      observe,
      // Deprecated rangeStart/rangeEnd from framer-motion 13.0–13.4. Removed in v14.
      ...range
    }) {
      if (this.allowFlatten) {
        this.animation.effect?.updateTiming({ easing: "linear" });
      }
      this.animation.onfinish = null;
      if (timeline && supportsScrollTimeline()) {
        this.animation.timeline = timeline;
        Object.assign(this.animation, range);
        onAttach?.(this.animation);
        return noop;
      } else {
        return observe(this);
      }
    }
  };

  // ../../../home/aap/WorkSpace/Codex/Robot-System/presentation/node_modules/motion-dom/dist/es/animation/GroupAnimation.mjs
  var GroupAnimation = class {
    constructor(animations) {
      this.stop = () => this.runAll("stop");
      this.animations = animations.filter(Boolean);
    }
    get finished() {
      return Promise.all(this.animations.map((animation) => animation.finished));
    }
    /**
     * TODO: Filter out cancelled or stopped animations before returning
     */
    getAll(propName) {
      return this.animations[0][propName];
    }
    setAll(propName, newValue) {
      for (let i = 0; i < this.animations.length; i++) {
        this.animations[i][propName] = newValue;
      }
    }
    attachTimeline(timeline) {
      const subscriptions = this.animations.map((animation) => animation.attachTimeline(timeline));
      return () => {
        subscriptions.forEach((cancel, i) => {
          cancel && cancel();
          this.animations[i].stop();
        });
      };
    }
    get time() {
      return this.getAll("time");
    }
    set time(time2) {
      this.setAll("time", time2);
    }
    get speed() {
      return this.getAll("speed");
    }
    set speed(speed) {
      this.setAll("speed", speed);
    }
    get state() {
      return this.getAll("state");
    }
    get startTime() {
      return this.getAll("startTime");
    }
    get duration() {
      return getMax(this.animations, "duration");
    }
    get iterationDuration() {
      return getMax(this.animations, "iterationDuration");
    }
    runAll(methodName) {
      this.animations.forEach((controls) => controls[methodName]());
    }
    play() {
      this.runAll("play");
    }
    pause() {
      this.runAll("pause");
    }
    cancel() {
      this.runAll("cancel");
    }
    complete() {
      this.runAll("complete");
    }
  };
  function getMax(animations, propName) {
    let max = 0;
    for (let i = 0; i < animations.length; i++) {
      const value = animations[i][propName];
      if (value !== null && value > max) {
        max = value;
      }
    }
    return max;
  }

  // ../../../home/aap/WorkSpace/Codex/Robot-System/presentation/node_modules/motion-dom/dist/es/animation/GroupAnimationWithThen.mjs
  var GroupAnimationWithThen = class extends GroupAnimation {
    then(onResolve, _onReject) {
      return this.finished.finally(onResolve).then(() => {
      });
    }
  };

  // ../../../home/aap/WorkSpace/Codex/Robot-System/presentation/node_modules/motion-dom/dist/es/animation/utils/active-animations.mjs
  var animationMaps = /* @__PURE__ */ new WeakMap();
  var animationMapKey = (name, pseudoElement = "") => `${name}:${pseudoElement}`;
  function getAnimationMap(element) {
    let map = animationMaps.get(element);
    if (!map) {
      map = /* @__PURE__ */ new Map();
      animationMaps.set(element, map);
    }
    return map;
  }

  // ../../../home/aap/WorkSpace/Codex/Robot-System/presentation/node_modules/motion-dom/dist/es/animation/utils/resolve-transition.mjs
  function resolveTransition(transition, parentTransition) {
    if (transition?.inherit && parentTransition) {
      const { inherit: _, ...rest } = transition;
      return { ...parentTransition, ...rest };
    }
    return transition;
  }

  // ../../../home/aap/WorkSpace/Codex/Robot-System/presentation/node_modules/motion-dom/dist/es/animation/utils/get-value-transition.mjs
  function getValueTransition(transition, key) {
    const valueTransition = transition?.[key] ?? transition?.["default"] ?? transition;
    if (valueTransition !== transition) {
      return resolveTransition(valueTransition, transition);
    }
    return valueTransition;
  }

  // ../../../home/aap/WorkSpace/Codex/Robot-System/presentation/node_modules/motion-dom/dist/es/utils/border-radius.mjs
  var cornerRadiusProps = [
    "borderTopLeftRadius",
    "borderTopRightRadius",
    "borderBottomRightRadius",
    "borderBottomLeftRadius"
  ];

  // ../../../home/aap/WorkSpace/Codex/Robot-System/presentation/node_modules/motion-dom/dist/es/animation/waapi/utils/px-values.mjs
  var pxValues = /* @__PURE__ */ new Set([
    // Border props
    "borderWidth",
    "borderTopWidth",
    "borderRightWidth",
    "borderBottomWidth",
    "borderLeftWidth",
    "borderRadius",
    ...cornerRadiusProps,
    // Positioning props
    "width",
    "maxWidth",
    "height",
    "maxHeight",
    "top",
    "right",
    "bottom",
    "left",
    "inset",
    "insetBlock",
    "insetBlockStart",
    "insetBlockEnd",
    "insetInline",
    "insetInlineStart",
    "insetInlineEnd",
    // Spacing props
    "padding",
    "paddingTop",
    "paddingRight",
    "paddingBottom",
    "paddingLeft",
    "paddingBlock",
    "paddingBlockStart",
    "paddingBlockEnd",
    "paddingInline",
    "paddingInlineStart",
    "paddingInlineEnd",
    "margin",
    "marginTop",
    "marginRight",
    "marginBottom",
    "marginLeft",
    "marginBlock",
    "marginBlockStart",
    "marginBlockEnd",
    "marginInline",
    "marginInlineStart",
    "marginInlineEnd",
    // Typography
    "fontSize",
    // Misc
    "backgroundPositionX",
    "backgroundPositionY"
  ]);

  // ../../../home/aap/WorkSpace/Codex/Robot-System/presentation/node_modules/motion-dom/dist/es/animation/keyframes/utils/apply-px-defaults.mjs
  function applyPxDefaults(keyframes, name) {
    for (let i = 0; i < keyframes.length; i++) {
      if (typeof keyframes[i] === "number" && pxValues.has(name)) {
        keyframes[i] = keyframes[i] + "px";
      }
    }
  }

  // ../../../home/aap/WorkSpace/Codex/Robot-System/presentation/node_modules/motion-dom/dist/es/utils/resolve-elements.mjs
  function resolveElements(elementOrSelector, scope, selectorCache) {
    if (elementOrSelector == null) {
      return [];
    }
    if (elementOrSelector instanceof EventTarget) {
      return [elementOrSelector];
    } else if (typeof elementOrSelector === "string") {
      let root = document;
      if (scope) {
        root = scope.current;
      }
      const elements = selectorCache?.[elementOrSelector] ?? root.querySelectorAll(elementOrSelector);
      return elements ? Array.from(elements) : [];
    }
    return Array.from(elementOrSelector).filter((element) => element != null);
  }

  // ../../../home/aap/WorkSpace/Codex/Robot-System/presentation/node_modules/motion-dom/dist/es/render/dom/style-computed.mjs
  function getComputedStyle(element, name) {
    const computedStyle = window.getComputedStyle(element);
    return isCSSVar(name) ? computedStyle.getPropertyValue(name) : computedStyle[name];
  }

  // ../../../home/aap/WorkSpace/Codex/Robot-System/presentation/node_modules/framer-motion/dist/es/animation/animators/waapi/animate-elements.mjs
  function animateElements(elementOrSelector, keyframes, options, scope) {
    if (elementOrSelector == null) {
      return [];
    }
    const elements = resolveElements(elementOrSelector, scope);
    const numElements = elements.length;
    invariant(Boolean(numElements), "No valid elements provided.", "no-valid-elements");
    const animationDefinitions = [];
    for (let i = 0; i < numElements; i++) {
      const element = elements[i];
      const elementTransition = { ...options };
      if (typeof elementTransition.delay === "function") {
        elementTransition.delay = elementTransition.delay(i, numElements);
      }
      for (const valueName in keyframes) {
        let valueKeyframes = keyframes[valueName];
        if (!Array.isArray(valueKeyframes)) {
          valueKeyframes = [valueKeyframes];
        }
        const valueOptions = {
          ...getValueTransition(elementTransition, valueName)
        };
        valueOptions.duration && (valueOptions.duration = secondsToMilliseconds(valueOptions.duration));
        valueOptions.delay && (valueOptions.delay = secondsToMilliseconds(valueOptions.delay));
        const map = getAnimationMap(element);
        const key = animationMapKey(valueName, valueOptions.pseudoElement || "");
        const currentAnimation = map.get(key);
        currentAnimation && currentAnimation.stop();
        animationDefinitions.push({
          map,
          key,
          unresolvedKeyframes: valueKeyframes,
          options: {
            ...valueOptions,
            element,
            name: valueName,
            allowFlatten: !elementTransition.type && !elementTransition.ease
          }
        });
      }
    }
    for (let i = 0; i < animationDefinitions.length; i++) {
      const { unresolvedKeyframes, options: animationOptions } = animationDefinitions[i];
      const { element, name, pseudoElement } = animationOptions;
      if (!pseudoElement && unresolvedKeyframes[0] === null) {
        unresolvedKeyframes[0] = getComputedStyle(element, name);
      }
      fillWildcards(unresolvedKeyframes);
      applyPxDefaults(unresolvedKeyframes, name);
      if (!pseudoElement && unresolvedKeyframes.length < 2) {
        unresolvedKeyframes.unshift(getComputedStyle(element, name));
      }
      animationOptions.keyframes = unresolvedKeyframes;
    }
    const animations = [];
    for (let i = 0; i < animationDefinitions.length; i++) {
      const { map, key, options: animationOptions } = animationDefinitions[i];
      const animation = new NativeAnimation(animationOptions);
      map.set(key, animation);
      animation.finished.finally(() => map.delete(key));
      animations.push(animation);
    }
    return animations;
  }

  // ../../../home/aap/WorkSpace/Codex/Robot-System/presentation/node_modules/framer-motion/dist/es/animation/animators/waapi/animate-style.mjs
  var createScopedWaapiAnimate = (scope) => {
    function scopedAnimate(elementOrSelector, keyframes, options) {
      return new GroupAnimationWithThen(animateElements(elementOrSelector, keyframes, options, scope));
    }
    return scopedAnimate;
  };
  var animateMini = /* @__PURE__ */ createScopedWaapiAnimate();

  // motion-source.js
  var motionPreference = window.matchMedia("(prefers-reduced-motion: reduce)");
  var toggle = document.querySelector(".motion-toggle");
  var steps = Array.from(document.querySelectorAll(".step"));
  var scenes = steps.map((step) => document.getElementById(step.getAttribute("aria-controls")));
  var sceneNotice = document.querySelector("#scene-announcement");
  var captureSwitch = document.getElementById("capture-switch");
  var captureButtons = [...captureSwitch.querySelectorAll("button")];
  var captures = captureButtons.map((button) => document.getElementById(button.getAttribute("aria-controls")));
  var captureCaption = document.getElementById("hero-capture-caption");
  var ramChoices = Array.from(document.querySelectorAll("[data-ram]"));
  var command = document.getElementById("training-command");
  var russian = document.documentElement.lang === "ru";
  var text = russian ? {
    systemMotion: "\u0411\u0435\u0437 \u0430\u043D\u0438\u043C\u0430\u0446\u0438\u0438 (\u0441\u0438\u0441\u0442\u0435\u043C\u0430)",
    enableMotion: "\u0412\u043A\u043B\u044E\u0447\u0438\u0442\u044C \u0430\u043D\u0438\u043C\u0430\u0446\u0438\u044E",
    disableMotion: "\u0411\u0435\u0437 \u0430\u043D\u0438\u043C\u0430\u0446\u0438\u0438",
    copied: "\u041A\u043E\u043C\u0430\u043D\u0434\u0430 \u0441\u043A\u043E\u043F\u0438\u0440\u043E\u0432\u0430\u043D\u0430.",
    copyFallback: "\u041A\u043E\u043C\u0430\u043D\u0434\u0430 \u0432\u044B\u0434\u0435\u043B\u0435\u043D\u0430. \u041D\u0430\u0436\u043C\u0438\u0442\u0435 Ctrl+C \u0438\u043B\u0438 \u2318C.",
    scene: (index, count) => `\u042D\u043A\u0440\u0430\u043D ${index} \u0438\u0437 ${count}`
  } : {
    systemMotion: "Motion off (system)",
    enableMotion: "Enable animation",
    disableMotion: "Disable animation",
    copied: "Command copied.",
    copyFallback: "Command selected. Press Ctrl+C or \u2318C to copy.",
    scene: (index, count) => `Screen ${index} of ${count}`
  };
  var sceneAnimation;
  var captureAnimation;
  var optOut = false;
  var activeScene = 0;
  var activeCapture = 0;
  function settleCapture() {
    captureAnimation?.cancel();
    captureAnimation = void 0;
    for (const [index, panel] of captures.entries()) {
      const active = index === activeCapture;
      delete panel.dataset.transition;
      panel.hidden = !active;
      panel.inert = !active;
      captureButtons[index].setAttribute("aria-pressed", String(active));
      captureButtons[index].tabIndex = active ? 0 : -1;
    }
  }
  function showCapture(index) {
    if (index === activeCapture) return;
    const previousIndex = activeCapture;
    activeCapture = index;
    captureCaption.textContent = captures[index].dataset.caption;
    settleCapture();
    if (optOut || motionPreference.matches) return;
    const previous = captures[previousIndex];
    const next = captures[index];
    previous.hidden = false;
    previous.dataset.transition = "outgoing";
    next.dataset.transition = "incoming";
    const from = index > previousIndex ? "inset(0 100% 0 0)" : "inset(0 0 0 100%)";
    const animation = animateMini(next, { clipPath: [from, "inset(0 0 0 0)"] }, {
      duration: 0.42,
      ease: [0.24, 0.72, 0.25, 1]
    });
    captureAnimation = animation;
    animation.then(() => {
      if (captureAnimation === animation) settleCapture();
    });
  }
  function applyMotionPreference() {
    const reduced = optOut || motionPreference.matches;
    document.body.classList.toggle("reduce-motion", reduced);
    toggle.setAttribute("aria-pressed", String(reduced));
    toggle.disabled = motionPreference.matches;
    toggle.textContent = motionPreference.matches ? text.systemMotion : optOut ? text.enableMotion : text.disableMotion;
    if (reduced) {
      sceneAnimation?.cancel();
      settleCapture();
    }
  }
  function showScene(index, userAction) {
    sceneAnimation?.cancel();
    activeScene = index;
    for (const [position, scene] of scenes.entries()) {
      scene.hidden = position !== index;
      steps[position].setAttribute("aria-pressed", String(position === index));
    }
    if (userAction) {
      sceneNotice.textContent = `${text.scene(index + 1, scenes.length)}. ${scenes[index].querySelector("h3").textContent}.`;
    }
    if (userAction && !optOut && !motionPreference.matches) {
      sceneAnimation = animateMini(scenes[index].firstElementChild, {
        opacity: [0.45, 1],
        transform: ["translateY(10px)", "translateY(0px)"]
      }, { duration: 0.38, ease: [0.17, 0.72, 0.23, 1] });
    }
  }
  function setRam(gib) {
    for (const item of ramChoices) {
      item.setAttribute("aria-pressed", String(item.dataset.ram === gib));
    }
    command.textContent = `python3 -B install.py training-vm --ram-gib ${gib} --vcpus 4`;
  }
  toggle.hidden = false;
  toggle.addEventListener("click", () => {
    optOut = !optOut;
    applyMotionPreference();
  });
  motionPreference.addEventListener("change", applyMotionPreference);
  applyMotionPreference();
  captureSwitch.hidden = false;
  settleCapture();
  for (const [index, button] of captureButtons.entries()) {
    button.addEventListener("click", () => showCapture(index));
    button.addEventListener("keydown", (event) => {
      if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
      event.preventDefault();
      const step = event.key === "ArrowRight" ? 1 : -1;
      const next = (index + step + captureButtons.length) % captureButtons.length;
      showCapture(next);
      captureButtons[next].focus();
    });
  }
  document.querySelector(".boot-nav").hidden = false;
  for (const [index, step] of steps.entries()) {
    step.addEventListener("click", () => showScene(index, true));
    step.addEventListener("keydown", (event) => {
      const shifts = { ArrowLeft: -1, ArrowRight: 1, ArrowDown: 1, ArrowUp: -1 };
      const shift = shifts[event.key];
      if (shift === void 0) return;
      event.preventDefault();
      const next = (activeScene + shift + steps.length) % steps.length;
      steps[next].focus();
      showScene(next, true);
    });
  }
  showScene(0, false);
  document.querySelector(".preset").hidden = false;
  for (const choice of ramChoices) {
    choice.addEventListener("click", () => setRam(choice.dataset.ram));
  }
  setRam("30");
  for (const button of document.querySelectorAll("[data-copy]")) {
    button.hidden = false;
    button.addEventListener("click", async () => {
      const snippet = document.getElementById(button.dataset.copy);
      const copyFeedback = document.getElementById(button.dataset.feedback || "copy-feedback");
      try {
        await navigator.clipboard.writeText(snippet.textContent);
        copyFeedback.textContent = text.copied;
      } catch {
        const range = document.createRange();
        range.selectNodeContents(snippet);
        const selection = window.getSelection();
        selection.removeAllRanges();
        selection.addRange(range);
        snippet.focus();
        copyFeedback.textContent = text.copyFallback;
      }
    });
  }
  var scheduled = false;
  function updateProgress() {
    scheduled = false;
    const available = document.documentElement.scrollHeight - window.innerHeight;
    const ratio = available > 0 ? Math.min(1, Math.max(0, window.scrollY / available)) : 0;
    document.documentElement.style.setProperty("--progress", String(ratio));
  }
  var clusterPlayback = document.getElementById("cluster-play");
  if (clusterPlayback) {
    const diagram = document.getElementById(clusterPlayback.getAttribute("aria-controls"));
    const poster = diagram.getAttribute("src");
    clusterPlayback.hidden = false;
    clusterPlayback.addEventListener("click", () => {
      const playing = clusterPlayback.getAttribute("aria-pressed") === "true";
      diagram.src = playing ? poster : diagram.dataset.gif;
      clusterPlayback.setAttribute("aria-pressed", String(!playing));
    });
  }
  window.addEventListener("scroll", () => {
    if (!scheduled) {
      window.requestAnimationFrame(updateProgress);
      scheduled = true;
    }
  }, { passive: true });
  window.addEventListener("resize", updateProgress);
  updateProgress();
  var languageSwitch = document.querySelector("[data-language-switch]");
  var alternatePage = new URL(languageSwitch.href);
  function keepLanguageLocation() {
    alternatePage.hash = location.hash;
    languageSwitch.href = alternatePage.href;
  }
  window.addEventListener("hashchange", keepLanguageLocation);
  keepLanguageLocation();
  var navigation = Array.from(document.querySelectorAll(".site-header nav a"));
  var visibleSections = /* @__PURE__ */ new Set();
  var observer = new IntersectionObserver((changes) => {
    for (const view of changes) {
      if (view.isIntersecting) visibleSections.add(view.target.id);
      else visibleSections.delete(view.target.id);
    }
    for (const link of navigation) {
      if (visibleSections.has(link.hash.slice(1))) link.setAttribute("aria-current", "location");
      else link.removeAttribute("aria-current");
    }
  }, { rootMargin: "-20% 0px -65% 0px" });
  for (const link of navigation) observer.observe(document.querySelector(link.hash));
  var costCard = document.getElementById("cloud-cost");
  var currency = new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    minimumFractionDigits: 4,
    maximumFractionDigits: 4
  });
  for (const scenario of ["cpu", "gpu"]) {
    const minutes = document.getElementById(scenario + "-minutes");
    const output = document.getElementById(scenario + "-cost");
    const rate = Number(costCard.dataset[scenario + "Rate"]);
    const update = () => {
      if (!Number.isFinite(minutes.valueAsNumber) || minutes.valueAsNumber < 1) {
        output.textContent = "\u2014";
        return;
      }
      output.textContent = currency.format(Math.ceil(minutes.valueAsNumber * 60) * rate / 3600);
    };
    minutes.addEventListener("input", update);
    update();
  }
})();
