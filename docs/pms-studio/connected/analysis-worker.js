// Keep the plot's 24 kHz autocorrelation off both the UI and audio paths.
import {analyze} from './inspect.js'
self.onmessage = ({data}) => {
  try {
    self.postMessage({series: data.map(analyze)})
  } catch (e) {
    self.postMessage({error: String(e)})
  }
}
