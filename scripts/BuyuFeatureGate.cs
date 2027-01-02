// Added only to the disposable WebGL split build. The title and lobby are
// fully interactive without the second module. Keep the original action
// (pointer, touch or gamepad) until the module is installed.
using System;
using System.Collections;
using System.Runtime.InteropServices;
using Buyu;
using UnityEngine;
using UnityEngine.UI;

namespace BuyuClient.Fishing
{
    internal sealed class BuyuFeatureGate
    {
        [DllImport("__Internal")]
        private static extern int BuyuFeatureState(int begin);

        private readonly MonoBehaviour owner;
        private bool ready;
        private bool waiting;

        internal BuyuFeatureGate(MonoBehaviour owner, GameObject lobby)
        {
            this.owner = owner;
            foreach (var button in lobby.GetComponentsInChildren<Button>(true))
            {
                var original = button.onClick;
                button.onClick = new Button.ButtonClickedEvent();
                button.onClick.AddListener(() => Invoke(original.Invoke));
            }
            foreach (var control in lobby.GetComponentsInChildren<BuyuRegisteredControl>(true))
                control.RouteThrough(Invoke);
        }

        internal void Invoke(Action action)
        {
            if (ready) action();
            else if (!waiting) owner.StartCoroutine(Load(action));
        }

        private IEnumerator Load(Action action)
        {
            waiting = true;
            var state = BuyuFeatureState(1);
            while (state == 0)
            {
                yield return null;
                state = BuyuFeatureState(0);
            }
            waiting = false;
            if (state < 0) yield break;
            ready = true;
            action();
        }
    }
}
