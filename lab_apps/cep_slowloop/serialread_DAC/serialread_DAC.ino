int ledPin = 11;
int i = 0;
float num = 0;
int numbytes = 0;
int incomingByte = 0;

void setup()
{
  analogWriteResolution(12);
  Serial.begin(9600); // USB is always 12 Mbit/sec
  //pinMode(ledPin, OUTPUT);
}

void loop()
{
  num = 0;
  numbytes = 0;
  
  numbytes = Serial.available();
  if (numbytes) {
    //digitalWrite(ledPin, HIGH);  // LED on
    for (i=0; i<numbytes; i++) {
      incomingByte = Serial.read();
      num = (10 * num) +  (incomingByte-'0');
    }
    if ( num>=0 || num<8000 ) {
      //digitalWrite(ledPin, HIGH);  // LED on
      analogWrite(A14, (int)num);
    }
    //digitalWrite(ledPin, LOW); // LED off
  }
}

