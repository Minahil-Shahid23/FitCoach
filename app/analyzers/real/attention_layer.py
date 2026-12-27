"""The custom layer of the trained models, copied from the training notebook."""

import tensorflow as tf


class AttentionLayer(tf.keras.layers.Layer):
    """Weighs the time steps and returns (context, weights).

    The class name and weight names must stay as they are, or saved models will not load.
    """

    def build(self, input_shape):
        self.W = self.add_weight(
            name="attention_weight",
            shape=(input_shape[-1], 1),
            initializer="random_normal",
            trainable=True,
        )
        self.b = self.add_weight(
            name="attention_bias",
            shape=(input_shape[1], 1),
            initializer="zeros",
            trainable=True,
        )
        super().build(input_shape)

    def call(self, inputs):
        e = tf.tanh(tf.tensordot(inputs, self.W, axes=1) + self.b)
        e = tf.squeeze(e, axis=-1)
        alpha = tf.nn.softmax(e, axis=1)
        context = tf.reduce_sum(inputs * tf.expand_dims(alpha, axis=-1), axis=1)
        return context, alpha
