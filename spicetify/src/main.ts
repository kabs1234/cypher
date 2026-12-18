import { CypherSession } from './session';
import { injectStyles } from './ui/styles';
import { wait } from './wait';

const POLL_INTERVAL_MILLISECONDS = 300;

void startWhenReady();

async function startWhenReady(): Promise<void> {
  while (!isSpicetifyReady()) {
    await wait(POLL_INTERVAL_MILLISECONDS);
  }
  injectStyles();
  new CypherSession().start();
}

function isSpicetifyReady(): boolean {
  return (
    typeof Spicetify !== 'undefined' &&
    Boolean(Spicetify.Player?.addEventListener) &&
    Boolean(Spicetify.Playbar?.Button) &&
    Boolean(Spicetify.PopupModal?.display)
  );
}
