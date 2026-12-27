USE `synthetic`;
CREATE TABLE `t` (`name` varchar(50) COLLATE utf8mb4_bin, `doc` text) ENGINE=InnoDB;
INSERT INTO `t` VALUES ('Anna','body=Hello%2C%0AAnna&x=1');
