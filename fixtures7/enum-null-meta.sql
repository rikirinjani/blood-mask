USE `synthetic`;
CREATE TABLE `t` (`state` enum('new','old') DEFAULT NULL) ENGINE=InnoDB;
INSERT INTO `t` VALUES ('new'),(NULL);
