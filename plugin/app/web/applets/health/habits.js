'use strict';
// The habits and their default cooldowns. The WhileAgent window reads the same rules (shell/index.html, HEALTH)
// to show a dot on the Health tab when something is due: keep the two in step.
const HABITS = [
  { id: 'eyes',    name: 'Rest your eyes', icon: '👀', every: 20, time: '20 s', hint: '20-20-20: look far away' },
  { id: 'breathe', name: 'Breathe',        icon: '🫁', every: 30, time: '~25 s', hint: 'three slow sighs' },
  { id: 'stretch', name: 'One stretch',    icon: '🙆', every: 40, time: '~15 s', hint: 'one move, then done' },
  { id: 'water',   name: 'Water',          icon: '💧', every: 45, time: '5 s',  hint: 'a few sips' },
  { id: 'stand',   name: 'Stand up',       icon: '🧍', every: 60, time: '10 s', hint: 'up, shoulders, down' },
];
const COOLDOWNS = [10, 15, 20, 30, 40, 45, 60, 90, 120];

// One move at a time, in rotation. Gentle: no pain, no bouncing.
const STRETCHES = [
  { name: 'Wrist flexor stretch', icon: '✋', how: 'Arm straight, palm up. With the other hand, gently pull the fingers down and back. 10 seconds, then switch hands.' },
  { name: 'Shoulder drop', icon: '🤷', how: 'Lift both shoulders to your ears, hold 3 seconds, then let them fall. Twice.' },
  { name: 'Neck tilt', icon: '🙂', how: 'Ear towards your shoulder, slowly. 8 seconds each side. Keep the other shoulder down.' },
  { name: 'Stand & reach', icon: '🙌', how: 'Stand up, lace your fingers and reach for the ceiling. Breathe out, lean a little left, then right.' },
  { name: 'Chest opener', icon: '🫶', how: 'Clasp your hands behind your back, straighten your arms and lift them a little. Shoulders back. 10 seconds.' },
  { name: 'Seated twist', icon: '🔄', how: 'Sit tall, hold the back of your chair and turn gently to one side. 8 seconds each way.' },
  { name: 'Chin tuck', icon: '😌', how: 'Look straight ahead and slide your chin back, as if making a double chin. Hold 3 seconds, 5 times.' },
  { name: 'Ankle circles', icon: '🦶', how: 'Lift one foot and draw slow circles with it, 5 each way. Then the other foot.' },
];

// Breathing patterns: phases of [label, seconds, circle size 0..1]
const BREATHS = {
  sigh: { name: 'Physiological sigh', rounds: 3, phases: [['Breathe in', 2, 0.8], ['A little more in', 1, 1], ['Long breath out', 5, 0.25]] },
  box:  { name: 'Box breathing', rounds: 2, phases: [['Breathe in', 3, 1], ['Hold', 3, 1], ['Breathe out', 3, 0.25], ['Hold', 3, 0.25]] },
};
