package com.behavioralbiometrics.flink;

import org.apache.flink.streaming.api.environment.StreamExecutionEnvironment;
import org.apache.flink.streaming.api.windowing.assigners.SessionWindows;
import org.apache.flink.streaming.api.windowing.time.Time;
import org.apache.flink.streaming.connectors.kafka.FlinkKafkaConsumer;
import org.apache.flink.streaming.connectors.kafka.FlinkKafkaProducer;

public class SessionWindowJob {
    public static void main(String[] args) throws Exception {
        StreamExecutionEnvironment env = StreamExecutionEnvironment.getExecutionEnvironment();
        
        // Kafka source: behavioral-events
        FlinkKafkaConsumer<BehavioralEvent> source = new FlinkKafkaConsumer<>(
            "behavioral-events",
            new BehavioralEventDeserializationSchema(),
            java.util.Properties.load(new java.io.FileInputStream("kafka.properties"))
        );
        
        env.addSource(source)
            .keyBy(BehavioralEvent::getSessionId)
            .window(SessionWindows.withGap(Time.seconds(30)))
            .aggregate(new SessionAggregateFunction())
            .addSink(new FlinkKafkaProducer<>(
                "session-aggregates",
                new SessionAggregateSerializationSchema(),
                java.util.Properties.load(new java.io.FileInputStream("kafka.properties"))
            ));
            
        env.execute("Behavioral Biometrics Session Aggregation");
    }
}
